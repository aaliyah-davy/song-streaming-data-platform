WITH stream_counts AS (
    SELECT 
        user_id,
        artist,
        COUNT(*) AS user_stream_count,
        RANK() OVER (PARTITION BY user_id ORDER BY COUNT(*) DESC, artist) AS rnk
    FROM gold.fct_streams
    WHERE is_stream = 1
    GROUP BY (user_id, artist)
)
SELECT  
    user_id,
    artist,
    user_stream_count
FROM stream_counts
WHERE rnk = 1
    -- AND user_id = 'u_lb_a271b5bb2d'; # Example
ORDER BY user_stream_count DESC
LIMIT 10;

