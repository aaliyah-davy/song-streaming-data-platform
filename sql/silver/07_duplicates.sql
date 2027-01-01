DROP MATERIALIZED VIEW IF EXISTS silver.duplicates CASCADE;

CREATE MATERIALIZED VIEW silver.duplicates AS
SELECT 
    event_id,
    payload ->> 'play_id' AS play_id, 
    (payload ->> 'ms_played')::integer AS ms_played, 
    kafka_partition,
    kafka_offset,
    ingested_at
FROM raw.user_duplicates
WHERE event_type = 'play_ended';

CREATE UNIQUE INDEX play_ended_duplicates_idx ON silver.duplicates (event_id, kafka_partition, kafka_offset);
