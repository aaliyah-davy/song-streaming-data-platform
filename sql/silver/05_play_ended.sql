DROP MATERIALIZED VIEW IF EXISTS silver.play_ended CASCADE;

CREATE MATERIALIZED VIEW silver.play_ended AS 
SELECT 
    event_id,
    (payload ->> 'schema_version')::integer AS schema_version,
    (payload ->> 'event_time')::timestamptz AS event_time,
    payload ->> 'user_id' AS user_id,
    payload ->> 'origin' AS origin,
    payload ->> 'play_id' AS play_id, 
    payload ->> 'track_id' AS track_id,
    (payload ->> 'ms_played')::integer AS ms_played, 
    payload ->> 'end_reason' AS end_reason,
    ingested_at
FROM raw.user_events
WHERE event_type = 'play_ended';

CREATE UNIQUE INDEX play_ended_idx ON silver.play_ended (event_id);