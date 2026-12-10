# Headliner Questions
1. How much did an artist earn from streams this month?
2. What are the top 5 trending songs this week?
3. What is a given lister's most streamed artist?
4. How wrong would payouts be without deduplication?

## Question 1: How much did an artist earn from streams this month?
- revenue: amount earned by artist per stream instance (streams x $0.004)
- streams: plays that last at least 30 seconds
- month: 28 days
* Fields needed: track_id, event_date, ms_played
* Catalog: artist_name

## Question 2: What are the top 5 trending songs this week?
- trending: percentage increase in streams from previous time frame
- top: ranked by trending percentage increase (at least 100 streams)
- week: 7 days
* Fields needed: user_id, track_id, ms_played, event_date

## Question 3: What is a given listener's all-time most streamed artist?
- stream: at least 30 seconds played
- most streamed artist: artist with most amount of stream instances from given listener
* Fields needed: track_id, ms_played
* Catalog: artist_name

## Question 4: How wrong would payouts be without deduplication?
- revenue: amount earned by artist per stream instance (streams x $0.004)
- deduplication: preventing play instances (user_id, event_date) from appearing more than once
* Fields needed: user_id, track_id, ms_played, event_date
* Catalog: artist_name