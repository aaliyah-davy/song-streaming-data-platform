DROP MATERIALIZED VIEW IF EXISTS gold.payout_errors;

CREATE MATERIALIZED VIEW gold.payout_errors AS 
WITH duplicate_plays AS (
    SELECT 
        f.play_id,
        artist,
        start_ingested_at,
        d.ingested_at AS duplicate_ingested_at,
        d.ms_played,
        CASE 
            WHEN d.ms_played >= 30000 THEN 1
            ELSE 0
        END AS is_stream,
        kafka_partition,
        kafka_offset
    FROM gold.fct_streams f 
    INNER JOIN silver.duplicates d
        ON f.play_id = d.play_id
),
duplicate_payouts AS (
    SELECT 
        artist,
        COUNT(*) * 0.005 AS amt_paid_duplicates
    FROM duplicate_plays
    WHERE is_stream = 1
    GROUP BY artist
)
SELECT 
    p.artist, 
    amt_paid AS amt_paid_correct,
    amt_paid_duplicates AS amt_overpaid,
    amt_paid + amt_paid_duplicates AS amt_paid_inflated
FROM gold.payouts p
INNER JOIN duplicate_payouts dp 
    ON p.artist = dp.artist;

CREATE UNIQUE INDEX payout_error_artist_idx ON gold.payout_errors (artist);