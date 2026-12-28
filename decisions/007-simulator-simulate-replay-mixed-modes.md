# Simulator: Simulate, Replay, Mixed Modes
services/simulator/simulate_events.py is composed of two classes and several small functions called in main(). It can be run with the following arguments: 
- `--events-per-second` (`-e`) - affects how long to sleep between posts to the collector
- `--seed` (`-s`) - seed set for the `random` package, ensures reproducibility of ranked track selection, users, etc.
- `--len-runtime` (`-l`) - how long to run the script (in minutes)
- `--batch-max` (`-b`) - max amount of events to post at a time
- `--mode` (`-m`) - either `simulate`, `replay`, or `mixed`
- `--duplicate-rate` (`-d`) - what fraction of events to duplicate
- `--late-rate` (`-t`) - what fraction of events to delay
- `--malformed-rate` (`-a`) - what fraction of events to malform

## Simulate Events
All simulated `user_id`s and catalog tracks are extracted for downstream simulated events. Events are generated for randomly selected users and anywhere from 1 to 20 tracks. Track selection is with replacement based on ranked weights called on a randomly shuffled version of the track list; the rank weight is 1/(position^1.2), position being each track's position in the shuffled tracks. This ensures that the 1-20 tracks chosen for each user has overall trends that reflect in the downstream dashboard; it'll make it possible to answer the headline questions about trending songs and most streamed artists. 

A user's listening session start time was timezone aware (consistent in a user's listening session) and set for any hour between 11/13/2026 and 12/13/2026 to get event times around the extraction date for ListenBrainz users (12/13/2026). Every play had a `play_started` and `play_ended` event (with a shared `play_id`), but about every 10th play overall (across users) had a `track_liked` event (track is liked if hash modulo 10 is 0). A play's `end_reason` was randomly selected with weights of 0.7 for `finished` and 0.3 for `skipped`. When a song is `finished`, the `ms_played` is randomly selected between 80% to 100% of the track's duration while `skipped` is between 5% and 80%. 

Tested were the following:
- `event_type` in payload matched expected model
- `play_started` and `play_ended` events share the same `play_id` for the same play
- `track_liked`, `play_started`, and `play_ended` share the same `track_id` per play
- `play_ended` event datetime was less than or equal to the `play_started` datetime plus the duration of the song
- `track_liked` datetime was greater than or equal to `play_started` datetime and less than or equal to `play_ended` datetime (all timezone aware)


## Replay and Mixed Models
To get real events with the same event schema, ListenBrainz "replays" were generated in a similar fashion as simulated play events detailed above but only for tracks with a `track_id` in silver.tracks. ListenBrainz doesn't have an end time for each listen, so the end time was implied from the next `listened_at` timestamp provided. If the next `listened_at` timestamp is provided, the time played is the future minus the current; if the gap between the next timestamp is greater than the duration of the track, the time played is set to the duration of the track. If the next `listened_at` timestamp is not provided, the time played is randomly chosen with the same method and weights as the simulated events. Each listening session was chunked, choosing a random amount (1-20) songs per session with a cursor per user to keep track of their next song. Users were dropped from the loop when they ran out of tracks to replay.

`track_liked` events are simulated for real users as well for whenever the hash modulo 10 is equal to 0. Skips were candidates for a like event because there are cases when a user might listen to part of a track but still like it, like when skipping around an album to choose favorite songs or add them to a playlist. Play ids and event ids were able to be deterministic because real listens have unique `listened_at` timestamps whereas simulated events were random. The `replay` mode continues until either time runs out or there are no more ListenBrainz users to replay listens for. 

`mixed` mode runs both ListenBrainz and simulated play events.

Tested were the following:
- `ms_played` lined up with logic detailed above
- duplicate runs resulted in the same set of play events
- if a track is liked, hash modulo 10 is 0
- `play_started` event time is the same as `listened_at`
- the same tests as simulated


## Injected Problems
Three possible injection types are available: malformed, duplicate, and late; all can be set at once or by itself in a given script run. Each injection is set by a float (0-1) to signify the rate of the specified injection. Malformed events go to events.dlq and can have either of the following issues: missing `event_type`, `track_id` set to `None`, `event_type` set to `play_paused` (which is not a valid event type), timezone removed (if not `play_ended`), `ms_played` set to its negative if not zero and -1 if zero. Duplicate events are inserted right after their original. Late events show up 10 spots after their original index. Logs for each event, their original `event_type`, their `origin`, and their `kind` (normal, duplicate, malformed, or late) are written to logs/sent_events.csv.

Tested were the following (each injection rate set to 0.3):
- malformed events raised a `ValidationError` and all other events were validated
- the length of the batch matched the length of the logs
- each `event_id` in a batch matched the `event_id` of the respective log
- the number of duplicates matched the length of the batch minus the number of unique `event_id`s
- all possible injection types were present in the logs (and that normal events were present as well)