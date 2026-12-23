# Events: Schema and Collector API
As per the diagram in docs/DESIGN.md, simulated users will have simulated events for plays which will be sent to a "collector" API, the kafka producer for each event. The events get sent to topics events.user if valid or events.dlq if invalid. There will also be replay events for ListenBrainz users. Both will use the Catalog API (endpoint `/tracks`) detailed in decisions/005-silver-tracks-listens.md. The simulator also uses `/users`, and replay uses `/users/{user_id}/listens`.

## Events Schema
I designed event schemas for each play started/ended and track liked in services/common/events.py. I used Pydantic to set data types for validation and had a custom base model that all events inherited with event_id (UUID), schema_version (so far it's 1 but in version 2 of this project it will be Literal[1,2]), event_time (timezone aware datetime), user_id (u_lb_… / u_sim_… pattern checked), and origin. (Note: Literal is from python's typing module and pydantic enforces it with validation that restricts a given field's value to only one of the pre-stated options). Each event only carries IDs because catalog details will come from joins in 'gold'. `is_stream` is computed in gold and not sent in the event. Each `play_ended` event has the option for `unknown` as well as `skipped`, and `finished`, the definition of which will be decided later on in the project. For example, `skipped` could be when >=20% of the song is left, and the percentage would be calculated from (`duration_ms` - `ms_played`) / `duration_ms`.

In my event schema design, I made a discriminated union of each event type so that each model can be validated using Pydantic's `TypeAdapter`, which allows for validation of models that aren't a BaseModel class like a union (unions can't be called without the type adapter). I tested each sample event (docs/events.md) and invalid events for model type, missing timezones, null `event_type`, a missing field, an undeclared `event_type`, missing `event_type`, and negative `ms_played`.

## Collector API
The collector posts events to Kafka using FastAPI with a `lifespan` function that, when the app starts, initiates the producer then pauses while the app serves each request, and when the app shuts down, flushes the producer (tries to send remaining events to their Kafka topic(s)) then shuts down the producer. With every request, the sent batch of events (expected as a list of dictionaries/json objects) is iterated, and each event is validated with the event adapter for the schema detailed above and sent to either events.user if valid or events.dlq if invalid; each valid and invalid event is counted and returned per request. The producer is also flushed per request.

For every event, the collector calls poll(0) on the producer which runs the delivery callbacks for finished messages, meaning delivery reports aren't accumulated in memory in each iteration. In addition to the `ValidationError` previously mentioned, the Collector API checks for events that failed to reach Kafka and cannot be retried (error 500), retriable failed events (error 503), and events that haven't been sent due to Kafka timing out from a flush (error 503). With every delivery attempt of each event to Kafka, if the send is successful, it's logged and the request continues and if the send failed, an error is logged and the count of failed events is incremented with a tracker. This tracker locks the count update for every failed event so that multiple threads can't try to increment the failure count at the same time; this keeps the failed event count accurate.

This API is tested in tests/test_collector.py with pytest using pytest's `monkeypatch` fixture (automatically done during runtime, import not needed). `monkeypatch` is able to take a python module and replace an attribute or object in it with the replacement attribute/object indicated in its parameters. This is only done per test; after each test, the module is restored. Multiple objects can be replaced, but in these tests, only the Kafka producer was replaced.

- a `FakeProducer` class is created and replaces the real producer in test with `monkeypatch`
- the `produce()` method in `FakeProducer` simply appends the normal parameters to a list of dictionaries
- `FakeProducer` accepts `flush_return` where the number of unflushed events can be manually set for test
- if `flush_return` is greater than 0, this raises a 503 error

- `FakeProducer` also accepts `delivery_error` (default `None`) which takes a `FakeError` instance
- the `FakeError` class is simple and is used for testing events that failed to send to Kafka (503 or 500 errors above)
- `FakeError` has one method called `retriable()`, which returns a manually set bool to the aforementioned tracker
- if the fakeerror instance sets `retriable()` to `False`, a 500 error is raised
- if the fakeerror instance sets `retriable()` to `True`, a 503 error is raised

- Normal 202 responses are also tested for both valid and invalid events (their respective topics verified)