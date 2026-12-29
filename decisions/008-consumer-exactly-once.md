# Consumer

## New Bronze Tables
Two new tables were created for two kinds of events: duplicates and non-malformed (normal/late). Duplicates go to `raw.user_duplicates` and the first occurrence of each non-malformed event goes to `raw.user_events`. Both tables have the same fields: `event_id`, `event_type`, `payload`, `kafka_partition`, `kafka_offset`, and  `ingested_at` timestamp. The primary key for `raw.user_events` is `event_id` but for `raw.user_duplicates` it's `event_id`, `kafka_partition`, and `kafka_offset` since multiple duplicates may have the same `event_id` but have unique partition and offset combinations. `raw.user_events` is the main events table that will answer most of my headline questions and `raw.user_duplicates` will help to answer the headline question about how wrong an artist's payout would be if duplicates weren't caught.

## Running The Consumer
The consumer reads up to 100 messages at a time, checking for errors and sending each message one at a time to their respective tables. Each successful read, error, and send is logged at the appropriate level and the Kafka offsets only commit if any messages were processed. The loop is wrapped in a `try` / `finally` block in case of crashes so that the consumer always closes. While testing, the `while` loop was set to end after 10 successive attempts at reading messages that return an empty list. After the test was complete, the loop now only ends when interrupted (like with `Ctrl` + `C`) which triggers a clean shutdown.

Tests and checks: 
1. The sent messages were counted for both bronze tables detailed above and the counts for `raw.user_events` were verified to equal the number of unique `event_id`s in the logs for non-malformed events. 
2. After the consumer was run the first time, it was rerun to verify that no new messages were consumed/sent.
3. The simulator was run the same time as the consumer then the consumer was stopped halfway through and restarted a couple minutes later. (1.) was run again to verify the new counts still matched.

## Exactly Once Tests
While testing the consumer counts, it was incidentally found that some listens from ListenBrainz had the exact same `listened_at` timestamps (from the same user) which resulted in duplicate events sent to the topic `events.user`, but the consumer correctly caught the duplicates and sent them to the right bronze table. 

Three more cases were purposefully constructed to verify if the consumer only sends each event to either bronze table exactly once. With the consumer stopped, the simulator was run for 10 minutes with low rates of duplicates, late events, and malformed events to ensure enough time and adequate scenarios for the consumer downstream. Each case below was run in succession and checked all at once after the fact.

#### Case 1 (killed mid-batch)
The consumer was started, ran for a few seconds, then was killed (`pkill -9 -f services/consumer/main.py`) rather than the clean shutdown mentioned above. It was restarted then killed again so that there's a backlog.

#### Case 2 (killed between commits)
Between committing to the Postgres and committing the Kafka offsets, the script was set to sleep for 30 seconds to slow down the consumer between batches. During a sleep, the consumer was killed again, restarted to let a few batches through, then cleanly shut down with `Ctrl` + `C`.

#### Case 3 (order test)
Instead of committing to Postgres first, the order of commits was swapped and the Kafka offsets commit first then Postgres. Between these re-ordered commits, a `RuntimeError` was deliberately raised and the consumer was run until it crashed there. It was then restarted. In this way, the batch it crashed on gets skipped-- Postgres never receives it.

#### The Verdict
Ultimately, the cases passed and the total number of events in both bronze tables matched the number of non-malformed events in the simulator logs. As for Case 3, 95 unique `event_id`s (the consumer reads about 100 events per batch) were missing from Postgres which verified that these events were skipped by the raised error. After resetting the offset in Kafka and re-running the consumer, the missing events were processed and showed up in the counts of new events sent to Postgres.

#### Issues
Prior to the all clear, a couple issues arose. First, after running Case 3, the event count disparity didn't occur. It was only after rerunning the consumer on new events (5 minutes of the simulator) and cleanly shutting it down that re-doing Case 3 produced the expected results with the 95 events skipped mentioned previously.

On the first reset of the offset, I found out that the original duplicates sql query in the script didn't account for an offset reset and `raw.user_duplicates` ballooned up to its expected events size plus the events from `raw.user_events`. Although the primary key was set on unique value combinations, the way the script was set up meant that events that were rightfully prevented from entering `raw.user_events` for a second time ended up in `raw.user_duplicates` as well-- that is, non-duplicates ended up in the duplicates table. To fix this, I changed the duplicates sql query to check that the `event_id`, `kafka_partition`, and `kafka_offset` were not already in `raw.user_events` and I deleted the non-duplicates from `raw.user_duplicates`. I then reset the offset, and re-ran the consumer to ensure that `raw.user_duplicates` stayed at the same expected count.

It was after fixing these issues that all Cases passed.