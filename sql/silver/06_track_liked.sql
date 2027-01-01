DROP MATERIALIZED VIEW IF EXISTS silver.track_liked CASCADE;

CREATE MATERIALIZED VIEW silver.track_liked AS 
SELECT 
    event_id,
    (payload ->> 'schema_version')::integer AS schema_version,
    (payload ->> 'event_time')::timestamptz AS event_time,
    payload ->> 'user_id' AS user_id,
    payload ->> 'origin' AS origin,
    payload ->> 'track_id' AS track_id,
    ingested_at
FROM raw.user_events
WHERE event_type = 'track_liked';

CREATE UNIQUE INDEX track_liked_idx ON silver.track_liked (event_id);
