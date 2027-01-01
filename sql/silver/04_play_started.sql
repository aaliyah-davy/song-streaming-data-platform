DROP MATERIALIZED VIEW IF EXISTS silver.play_started CASCADE;

CREATE MATERIALIZED VIEW silver.play_started AS
SELECT 
    event_id,
    (payload ->> 'schema_version')::integer AS schema_version,
    (payload ->> 'event_time')::timestamptz AS event_time,
    payload ->> 'user_id' AS user_id,
    payload ->> 'origin' AS origin,
    payload ->> 'play_id' AS play_id, 
    payload ->> 'track_id' AS track_id,
    ingested_at
FROM raw.user_events
WHERE event_type = 'play_started';

CREATE UNIQUE INDEX play_started_idx ON silver.play_started (event_id);