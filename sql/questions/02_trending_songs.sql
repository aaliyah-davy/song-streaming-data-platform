WITH week_starts AS (
    SELECT 
        max(end_event_time) AS max_end_time,
        (SELECT max(end_event_time) FROM gold.fct_streams) - INTERVAL '7 days' AS last_week_start,
        (SELECT max(end_event_time) FROM gold.fct_streams) - INTERVAL '14 days' AS week_prior_start
    FROM gold.fct_streams
),
last_week AS (
    SELECT
        COUNT(*) AS last_week_total,
        artist,
        song
    FROM gold.fct_streams
    WHERE end_event_time > (SELECT last_week_start FROM week_starts)
        AND end_event_time <= (SELECT max_end_time FROM week_starts)
        AND is_stream = 1
    GROUP BY (artist, song)
    HAVING COUNT(*) >= 10

),
week_prior AS (
    SELECT
        COUNT(*) AS week_prior_total,
        artist,
        song
    FROM gold.fct_streams
    WHERE end_event_time > (SELECT week_prior_start FROM week_starts)
        AND end_event_time <= (SELECT last_week_start FROM week_starts)
        AND is_stream = 1
    GROUP BY (artist, song)
),
trending_calc AS (
    SELECT 
        l.artist, 
        l.song,
        last_week_total,
        COALESCE(week_prior_total, 0) AS week_prior_total,
        (last_week_total - COALESCE(week_prior_total, 0)) AS raw_diff_total,
        ROUND(((last_week_total - COALESCE(week_prior_total, 0)) / NULLIF(COALESCE(week_prior_total, 0), 0)::numeric) * 100, 2) AS pct_increase
    FROM last_week l
    LEFT JOIN week_prior p 
        ON l.artist = p.artist
        AND l.song = p.song
)
SELECT *
FROM trending_calc
ORDER BY raw_diff_total DESC, pct_increase DESC NULLS LAST
LIMIT 5;