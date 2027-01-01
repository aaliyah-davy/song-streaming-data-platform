DROP MATERIALIZED VIEW IF EXISTS silver.plays CASCADE;

CREATE MATERIALIZED VIEW silver.plays AS 
SELECT 
    s.play_id,    
    s.schema_version,
    s.event_id AS start_event_id,
    e.event_id AS end_event_id,
    s.event_time AS start_event_time,
    e.event_time AS end_event_time,
    s.user_id,
    s.origin,
    s.track_id,
    s.ingested_at AS start_ingested_at,
    e.ingested_at AS end_ingested_at,
    ms_played,
    end_reason
FROM silver.play_started s 
INNER JOIN silver.play_ended e 
    ON s.play_id = e.play_id;

CREATE UNIQUE INDEX play_idx ON silver.plays (play_id);



