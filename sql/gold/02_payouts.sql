DROP MATERIALIZED VIEW IF EXISTS gold.payouts CASCADE;

CREATE MATERIALIZED VIEW gold.payouts AS
SELECT 
    artist,
    COUNT(*) * 0.005 AS amt_paid
FROM gold.fct_streams
WHERE is_stream = 1
GROUP BY artist;

CREATE UNIQUE INDEX payouts_artist_idx ON gold.payouts (artist);