SELECT 
    artist,
    ROUND(COUNT(*) * 0.005, 2) AS amt_paid_last_2_weeks
FROM gold.fct_streams
WHERE is_stream = 1
    AND end_event_time > (SELECT max(end_event_time) FROM gold.fct_streams) - INTERVAL '14 days'
    AND end_event_time <= (SELECT max(end_event_time) FROM gold.fct_streams)
GROUP BY artist
ORDER BY amt_paid_last_2_weeks DESC;
