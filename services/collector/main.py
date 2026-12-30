from confluent_kafka import KafkaError, KafkaException, Message, Producer
from contextlib import asynccontextmanager
from typing import Any
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, ValidationError
from datetime import datetime, timezone
from services.common.events import event_adapter
from dotenv import load_dotenv

import json, os, logging, threading


load_dotenv()
KAFKA_BOOTSTRAP_SERVERS = os.getenv('KAFKA_BOOTSTRAP_SERVERS')

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(name)s | %(message)s'
)
logger = logging.getLogger('kafka_events_api')

producer: Producer

@asynccontextmanager
async def lifespan(app: FastAPI):
    global producer
    producer = Producer({'bootstrap.servers': KAFKA_BOOTSTRAP_SERVERS})
    yield 
    remaining = producer.flush(timeout=10)
    if remaining > 0:
        logger.warning(
            'Shutdown flush timed out with %d undelivered events', 
            remaining
        )

app = FastAPI(lifespan=lifespan)

class DeliveryTracker:
    def __init__(self) -> None:
        self.failed = 0
        self.retriable = True
        self._lock = threading.Lock()

    def __call__(self, error: KafkaError | None, message: Message) -> None:
        if error is None:
            logger.debug(
                'Kafka delivered successfully | topic %s, partition %s, offset %s',
                message.topic(),
                message.partition(),
                message.offset()
            )
            return
        
        logger.error(
            'Kafka delivery failed | topic %s, key %s, error(s) %s',
            message.topic(),
            message.key(),
            error
        )
        with self._lock:
            self.failed += 1
            if not error.retriable():
                self.retriable = False
        

class AcceptedResponse(BaseModel):
    valid_event_count: int
    invalid_event_count: int

class ErrorResponse(BaseModel):
    detail: str

@app.get('/health')
def health():
    try:
        producer.list_topics(timeout=2)
        return {'status': 'ok'}
    except KafkaException as e:
        err = e.args[0]
        if err.code() in (KafkaError._TIMED_OUT, KafkaError._TRANSPORT):
            raise HTTPException(
                status_code=503, detail=f'Kafka broker unavailable: {err.str()}'
            )
        raise HTTPException(
            status_code=500, detail=f'Unexpected Kafka error: {err.str()}'
        )

@app.post(
    '/events', 
    status_code=status.HTTP_202_ACCEPTED,
    response_model=AcceptedResponse,
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            'model': ErrorResponse,
            'description': 'Kafka couldn\'t confirm events. Safe to retry.'
        },
        status.HTTP_500_INTERNAL_SERVER_ERROR: {
            'model': ErrorResponse,
            'description': 'Kafka rejected event(s).'
        }
    }
)
def post_events(events: list[dict[str, Any]]):
    valid_event_count = 0
    invalid_event_count = 0
    tracker = DeliveryTracker()

    for event in events:
        try:
            valid_event = event_adapter.validate_python(event)

            producer.produce(
                topic='events.user',
                key=valid_event.user_id,
                value=valid_event.model_dump_json(),
                on_delivery=tracker
            )

            valid_event_count += 1

        except ValidationError as exc:
            logger.warning(
                'Invalid event routed to DLQ | user_id %s, error(s) %s',
                event.get('user_id'),
                exc.errors(include_url=False)
            )

            dlq_payload = {
                'failed_at': datetime.now(timezone.utc).isoformat(),
                'error': exc.errors(include_url=False),
                'event': event
            }

            failed_key = event.get('user_id')
            key_fallback = str(failed_key) if failed_key is not None else None

            producer.produce(
                topic='events.dlq',
                key=key_fallback,
                value=json.dumps(dlq_payload, default=str),
                headers={'error_type': 'ValidationError'},
                on_delivery=tracker
            )

            invalid_event_count += 1

        producer.poll(0)

    remaining = producer.flush(timeout=10)
    if remaining > 0 or tracker.failed > 0:
        undelivered = remaining + tracker.failed
        logger.error(
            'Request error, undelivered events: pending %d | failed %d',
            remaining,
            tracker.failed
        )
        if remaining > 0 or tracker.retriable:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f'{undelivered} event(s) not stored in Kafka; retry',
                headers={'Retry-After': '5'}
            )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f'{undelivered} event(s) permanently rejected by Kafka'
        )

    return AcceptedResponse(
                valid_event_count=valid_event_count,
                invalid_event_count=invalid_event_count
            )
