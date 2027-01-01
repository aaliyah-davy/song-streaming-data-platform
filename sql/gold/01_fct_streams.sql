DROP MATERIALIZED VIEW IF EXISTS gold.fct_streams CASCADE;

CREATE MATERIALIZED VIEW gold.fct_streams AS
SELECT
    p.*,
    artist, 
    song,
    genre,
    home_country, 
    plan_tier,
    signup_date,
    CASE 
        WHEN p.ms_played >= 30000 THEN 1 
        ELSE 0 
    END AS is_stream
FROM silver.plays p
INNER JOIN silver.tracks t
    ON p.track_id = t.track_id
INNER JOIN silver.users u
    ON p.user_id =  u.user_id;

CREATE UNIQUE INDEX fct_play_idx ON gold.fct_streams (play_id);
