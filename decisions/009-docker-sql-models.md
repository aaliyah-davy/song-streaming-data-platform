# Docker compose.yaml and SQL Models

## Updating compose.yaml
In Docker's `compose.yaml` file, I added the `catalog`, `collector`, `consumer`, and `simulator` as services. `uvicorn` runs the `catalog` and `collector`, while `python3` runs the `consumer` and `simulator`. I created an image in the name of this repo `song-streaming-data-platform`. To the `catalog` and `collector`, I added healthchecks to make sure the APIs are up and running. `catalog` depends on the Postgres container being healthy, `collector` depends on Kafka being healthy, `consumer` depends on both Postgres and Kafka being healthy, and `simulator` depends on `catalog` and `collector` being healthy.

Building an image with these services makes it easy to run each step with one command: `docker compose up -d`. The image packages the code and `compose.yaml` defines the services, allowing that one command to start them all. The simulator also starts with this command and the default is a run time of 5 minutes with the mixed mode, but this default is modifiable. First, you'd run `docker compose up -d postgres kafka catalog collector consumer` (instead of `docker compose up -d`) to separate the simulator then run `docker compose run -T --rm simulator --argument-here value-here` for instance with as many arguments as desired. However, note that this will overwrite the `-m mixed` default in the `compose.yaml` file, so if mixed mode is desired, add it back to your set of arguments in the command.

In the Dockerfile, I copied the files from my machine into the container image and set a user to prevent using the root user, in line with security best practices. I tested my image with a container and it ran without error.

## SQL Models - Augmenting Silver, Creating Gold, Running Queries

### Materialized Views
Created silver materialized views for users and each type of event: `play_started`, `play_ended`, and `track_liked`, unpacking payload from `raw.user_events` and keeping the `ingested_at` field. From `raw.user_duplicates`, only pertinent information was extracted from duplicate `play_ended` events: `event_id`, `play_id`, `ms_played`, `kafka_partition`, and `kafka_offset`. This was because the relevant headline question about payout errors from duplicates would only be affected by duplicate `play_ended` events, assuming a naive pipeline that counts every `play_ended` row. Only `play_ended` events have `ms_played` which dictate whether or not a play is considered a stream. `silver.plays` was constructed from an inner join on `play_id` of `play_started` and `play_ended` events with event times, ingested times, and event ids for both. 

In the gold schema, there are three materialized views: `fct_streams`, `payouts`, and `payout_errors`. `gold.fct_streams` has all the fields from `silver.plays` as well as track data (`artist`, `song`, and `genre`), user information  (`home_country`, `plan_tier`, and `signup_date`), and a binary of whether a play is considered a stream (a stream is at least 30 seconds). `gold.payouts` is a simple aggregate of the total amount an artist has earned from streams; the amount of streams is multiplied by the rate $0.005. `gold.payout_errors` has both the correct total amount paid to an artist as well as the amount that would be overpaid if duplicates were not barred from entering `raw.user_events`.

## Queries: Headline Questions
1. How much did an artist earn from streams over the past two weeks?
`gold.fct_streams` was restricted to the last two weeks of data available and the number of streams were counted, the payout rate was applied and rounded to two decimals to match the dollars-and-cents format.

2. What are the top 5 trending songs this week?
Streams from the last week of data were compared to streams of the week prior only for songs that were streamed at least 10 times in the last week. The raw difference in streams was calculated; if the given song was not played the week prior, its count for the week prior was set to 0. For percentage increase, if the song wasn't played the week prior, the percentage was set to null. The results were ordered by raw total difference first then percentage increase (nulls were placed last) and the top five trending songs were extracted.

3. What is a given listener's most streamed artist?
Simple query: grouped by `user_id` and `artist`, counted the number of streams, ranked the count in descending order, and extracted each user's most streamed artist. Ties were broken alphabetically by artist so each user only had one most streamed artist.

4. How wrong would payouts be overall without deduplication?
Another simple query: sum the amount paid across artists, sum the amount that would be overpaid, and find the percentage that would be overpaid.