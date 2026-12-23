from fastapi.testclient import TestClient
from fastapi import status

import services.collector.main as collector

class FakeMessage:
    def __init__(self, topic, key):
        self._topic = topic
        self._key = key

    def topic(self):
        return self._topic

    def key(self):
        return self._key

class FakeError:
    def __init__(self, retriable: bool):
        self._retriable = retriable

    def retriable(self) -> bool:
        return self._retriable

class FakeProducer:
    def __init__(self, flush_return: int = 0, delivery_error: FakeError | None = None):
        self.flush_return = flush_return
        self.events: list[dict] = []
        self.delivery_error = delivery_error

    def produce(self, topic: str, key=None, value=None, headers=None, on_delivery=None):
        self.events.append(
            {
                'topic': topic,
                'key': key,
                'value': value,
                'headers': headers,
                'on_delivery': on_delivery
            }
        )

    def poll(self, timeout: float = 0):
        pass

    def flush(self, timeout: float = -1) -> int:
        if self.delivery_error is not None:
            for event in self.events:
                fakemessage = FakeMessage(event['topic'], event['key'])
                event['on_delivery'](self.delivery_error, fakemessage)
        return self.flush_return



def test_events_202(monkeypatch):
    fakeproducer = FakeProducer(flush_return=0)
    client = TestClient(collector.app)
    monkeypatch.setattr(collector, 'producer', fakeproducer, raising=False)

    payload = [
        {
            'event_type': 'play_ended', 'event_id': '3b52acc2-8259-4e42-ad78-aed2b74e15c7', 
            'schema_version': 1, 'event_time': '2026-12-21T03:46:00+05:30', 
            'user_id': 'u_sim_00061', 'origin': 'simulated',
            'play_id': 'jkdk20cn38cnw7cma747cn72f', 'track_id': '000021b6dd308b17df21ac69ccbeb2cd',
            'ms_played': 258000, 'end_reason': 'unknown'
        },
        {
            'event_type': None, 'event_id': '045afece-c698-4964-951d-6246105a7a34', 
            'schema_version': 1, 'event_time': '2026-12-21T03:46:00+05:30', 
            'user_id': 'u_sim_00062', 'origin': 'simulated',
            'play_id': 'lwdn4o4noir92-9c', 'track_id': 'e57cf7cb6254fcf4cb543f03c71c5726',
            'ms_played': 693000, 'end_reason': 'skipped'
        }
    ]

    response = client.post('/events', json=payload)

    assert response.status_code == status.HTTP_202_ACCEPTED
    assert response.json() == {'valid_event_count': 1, 'invalid_event_count': 1}
    assert len(fakeproducer.events) == 2
    assert fakeproducer.events[0]['topic'] == 'events.user'
    assert fakeproducer.events[0]['key'] == 'u_sim_00061'
    assert fakeproducer.events[1]['topic'] == 'events.dlq'

def test_events_503_timeout(monkeypatch):
    # Timeout -> 503
    fakeproducer = FakeProducer(flush_return=5)
    client = TestClient(collector.app)
    monkeypatch.setattr(collector, 'producer', fakeproducer, raising=False)

    ## This event is invalid but returning 5 for fakeproducer.flush() is what actually triggers the 503 error. 
    ## If captured, this event would go to events.dlq.
    payload = [
        {
            'event_type': 'play_paused', 'event_id': 'cab1298c-30c8-4750-9042-deccc4ab732d',
            'schema_version': 1, 'event_time': '2026-12-20T17:16:00-05:00', 
            'user_id': 'u_sim_00063', 'origin': 'simulated', 'track_id': '00011e6f4da93070ecd0e0f57120da67'
        }
    ]

    response = client.post('/events', json=payload)

    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert response.headers['Retry-After'] == '5'

def test_events_503_retriable(monkeypatch):
    # Failed event but still retriable -> 503
    delivery_error = FakeError(retriable=True)
    fakeproducer = FakeProducer(flush_return=0, delivery_error=delivery_error)
    client = TestClient(collector.app)
    monkeypatch.setattr(collector, 'producer', fakeproducer, raising=False)

    ## This event is valid but returning an error is what actually triggers DeliveryTracker; 
    # retriable set to true is what leads to the 503 error. 
    ## If captured, this event would go to events.user.
    payload = [
        {
            'event_type': 'play_started', 'event_id': 'c24fa3d7-1fbb-468d-b3ab-bc14e7b74f1e',
            'schema_version': 1, 'event_time': '2026-12-10T12:55:00-05:00', 
            'user_id': 'u_sim_00067', 'origin': 'simulated', 
            'play_id': 'nkh38dn4y40csnsy2934dc', 'track_id': 'd4771bd1bf02a0e6e9182f76a1d456d6'
        }
    ]

    response = client.post('/events', json=payload)

    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert response.headers['Retry-After'] == '5'


def test_events_500(monkeypatch):
    delivery_error = FakeError(retriable=False)
    fakeproducer = FakeProducer(flush_return=0, delivery_error=delivery_error)
    client = TestClient(collector.app)
    monkeypatch.setattr(collector, 'producer', fakeproducer, raising=False)

    # This event is valid but setting the fake delivery error.retriable() to False triggers the 500 error. 
    # If captured, this event would go to events.user.
    payload = [
        {
            'event_type': 'play_ended', 'event_id': 'c458f203-fc5c-4fdd-bc78-1522950ebbe1', 
            'schema_version': 1, 'event_time': '2026-12-01T23:16:00+01:00', 
            'user_id': 'u_sim_00062', 'origin': 'simulated',
            'play_id': 'xindi9e39fmr94304', 'track_id': 'e57cf7cb6254fcf4cb543f03c71c5726',
            'ms_played': 32600, 'end_reason': 'finished'
        }
    ]

    response = client.post('/events', json=payload)

    assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR