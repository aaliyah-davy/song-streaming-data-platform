# Silver Tables

## Cleanup Function
I made a cleanup function that normalizes an input column (applicable to non-latin characters as well), turns ampersand (&) into 'and', ', ' into ',', reduces multiple spaces to just one space, and removes accents.

## Tracks
I created a materialized view of the spotify dataset called silver.tracks for easier querying down the line. `song`, `album` and `artist` from the Spotify dataset were cleaned with the cleanup function above. 'nan' values were replaced with null, and rows with a null `song` were dropped. A `track_id` was created from concatenating `cleaned_artist`, `cleaned_song`, and `cleaned_album` with a pipe separator (|) and hashing (md5) the result. Duplicates were removed by selecting the first occurring row when partitioned by `track_id` and sorted by `source_row`, the order in which the row appears in the table. A `duration_ms` column was created from song_length; it converts the text 'mm:ss' into integer milliseconds.

## Listens
For ListenBrainz listen events, I generated another materialized view called silver.listens with `cleaned_artist_name`, `cleaned_track_name`, `cleaned_release_name` (album), extracted from each listen's payload. Checking the overlap between artist, song, and album in the extracted listens compared to the Spotify dataset, I found 57% of listens had an artist that appeared in the csv, for artist, song combinations there was a 22% overlap, and 14% for artist, song, and album combinations. Upon inspection, album names like "Greatest Hits '93 - '03" in the Spotify dataset didn't show up in ListenBrainz sometimes because the listener is listening to the original album or the platform they've connected to ListenBrainz doesn't have those particular curated albums on them, etc. Ultimately, I decided to match on artist and song, while keeping track_id for downstream merges with silver.tracks in gold tables.

## FastAPI
Set up catalog and listens querying of silver tables and raw.users table with FastAPI in services/catalog/main.py; tested with their `TestClient` module in tests/test_events.py. Made `Tracks`, `Artists`, `Users`, `UserListens`, and `Page` classes that inherite Pydantic's `BaseModel` for data validation checks. `Page` set the offset and limit for a query with a "forbidden" configuration for request parameters that have not been declared in services/catalog/main.py such as typing 'limt' instead of 'limit'. URLs included `/health`, `/tracks`, `/artists`, `/users`, and `/users/{user_id}/listens`. In `/health`, the health status of the postgres database was tested with a simple query (`SELECT 1`). Each of the other endpoints was ordered by one or two columns to ensure each page result followed the same order even after repeating the same requests, or setting various offsets and limits.

Tested were the following:
- valid requests returned a 200 status code
- requested limits that went above the preset page limit of 1000 were rejected
- misspelled or undeclared parameters were rejected with a 404 error, 422 for endpoints
- a requested user's listens were returned in order of oldest to newest
- the `/users` endpoint returned both ListenBrainz and simulated users