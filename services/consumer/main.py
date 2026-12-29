import os, psycopg, json, logging, signal, time
from dotenv import load_dotenv
from psycopg.types.json import Jsonb
from confluent_kafka import Consumer

load_dotenv()
POSTGRES_USER = os.getenv('POSTGRES_USER')
POSTGRES_PASSWORD = os.getenv('POSTGRES_PASSWORD')
POSTGRES_DB = os.getenv('POSTGRES_DB')
POSTGRES_PORT = os.getenv('POSTGRES_PORT')
POSTGRES_HOST = os.getenv('POSTGRES_HOST')

KAFKA_BOOTSTRAP_SERVERS = os.getenv('KAFKA_BOOTSTRAP_SERVERS')

conninfo = f'dbname={POSTGRES_DB} user={POSTGRES_USER} password={POSTGRES_PASSWORD} host={POSTGRES_HOST} port={POSTGRES_PORT}'

events_sql = '''
        INSERT INTO raw.user_events (event_id, event_type, payload, kafka_partition, kafka_offset)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (event_id) DO NOTHING RETURNING event_id;
        '''

duplicates_sql = '''
        INSERT INTO raw.user_duplicates (event_id, event_type, payload, kafka_partition, kafka_offset)
        SELECT %s, %s, %s, %s, %s
        WHERE NOT EXISTS (
            SELECT 1 FROM raw.user_events
            WHERE event_id = %s AND kafka_partition = %s AND kafka_offset = %s
        )
        ON CONFLICT (event_id, kafka_partition, kafka_offset) DO NOTHING;
        '''

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(name)s | %(message)s'
)
logger = logging.getLogger('kafka_events_consumer')

conf = {
    'bootstrap.servers': KAFKA_BOOTSTRAP_SERVERS,
    'group.id': 'user-events-loader',
    'auto.offset.reset': 'earliest', 
    'enable.auto.commit': False 
}

consumer = Consumer(conf)
consumer.subscribe(['events.user'])

running = True

def handle_shutdown(signum, frame):
    global running
    print(f'Received signal {signum}. Finishing current batch before shutdown...')
    running = False

signal.signal(signal.SIGTERM, handle_shutdown)
signal.signal(signal.SIGINT, handle_shutdown)


def load_raw_events(conninfo, events_sql, duplicates_sql):
    with psycopg.connect(conninfo) as conn, conn.cursor() as cur:
        cur.execute('SELECT count(*) FROM raw.user_events')
        before = cur.fetchone()[0]
        user_event_count = 0
        duplicate_count = 0
        processed_any = False
        try:
            while running:
                messages = consumer.consume(num_messages=100, timeout=1.0)
                processed_any = False
                if not messages:
                    continue
                for msg in messages:
                    if msg.error():
                        logger.error(
                            'Consumer failed to read message | topic %s, key %s, error(s) %s',
                            msg.topic(),
                            msg.key(),
                            msg.error()
                        )
                        continue
                    else:

                        logger.debug(
                            'Consumer read message successfully | topic %s, partition %s, offset %s',
                            msg.topic(),
                            msg.partition(),
                            msg.offset()
                        )
                        data = json.loads(msg.value().decode('utf-8'))
                        row = (data['event_id'], data['event_type'], Jsonb(data), msg.partition(), msg.offset())
                        cur.execute(events_sql, row)
                        processed_any = True

                        event_id = cur.fetchone()
                        if event_id is None:
                            duplicate_row = (data['event_id'], data['event_type'], Jsonb(data), msg.partition(), \
                                             msg.offset(), data['event_id'], msg.partition(), msg.offset())
                            cur.execute(duplicates_sql, duplicate_row)
                            duplicate_count += cur.rowcount

                            logger.debug(
                                'Message sent to raw.user_duplicates successfully | topic %s, partition %s, offset %s',
                                msg.topic(),
                                msg.partition(),
                                msg.offset()
                            )
                        else:
                            user_event_count += 1

                            logger.debug(
                                'Message sent to raw.user_events successfully | topic %s, partition %s, offset %s',
                                msg.topic(),
                                msg.partition(),
                                msg.offset()
                            )
                if processed_any:
                    conn.commit()
                    consumer.commit(asynchronous=False)
        finally:
            consumer.close()

        cur.execute('SELECT count(*) FROM raw.user_events')
        after = cur.fetchone()[0]

        print(f'new events consumed: {after - before}')
        print(f'events sent to raw.user_events: {user_event_count}')
        print(f'events sent to raw.user_duplicates: {duplicate_count}')

if __name__ == '__main__':
    load_raw_events(conninfo, events_sql, duplicates_sql)

