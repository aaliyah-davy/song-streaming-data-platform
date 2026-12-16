# Loading The Bronze (Raw) Table 
In bronze, I stored data exactly how it was received with the exception of the column names of the track catalog (Spotify dataset) which was changed to snake_case in the table itself, but ingested as is; the values themselves are never changed. This meant ingesting `Artist(s)` as `artist`, `Similarity Score 1` as `similarity_score_1`, etc.

I checked the csv dataset for null counts and maximum character lengths, which can be found in scripts/csv_inspect.ipynb but ultimately, I decided to make all but the similarity scores and `loaded_at` automatic timestamps `TEXT` rather than varchar with a character limit in line with a true raw table where character counts may be unknown. However, some information of source data may still be known like whether or not a field contains nulls. I set `NOT NULL` for `artist`, `song_length`, `genre`, similar artists and similarity scores, and `FLOAT8` for similarity scores as a result of my findings in the csv profiling step. It may seem inconsistent to treat something as unknown and others as known despite the fact that the dataset is small enough to know, but in a real-world setting (depending on the company and their data architecture), schemas are based on general expectations, some of which allow for known and others giving leeway for the vaguely known or unknown. Bronze is where the unknown is allowed to remain as is. Silver is where definitions get more stringent as data gets cleaned and transformed.

It's also worth noting that using the known in Bronze allows for problems to be found as soon as they leave the source, before they travel down the pipeline. For instance, CAST() instead of TRY_CAST for duckdb ingestion of similarity scores allows bad values to fail loudly instead of travel down the pipeline, and risking getting to end users.


## Loading the CSV
For loading the spotify dataset into raw.catalog_tracks, I used DuckDB because it reads quoted line breaks inside the lyrics correctly, it picks just the 14 columns I needed out of 39 while reading, and it handles messy CSVs with little setup. In a trial run with 5,000 songs, `Length` (`song_length`) was read as 3 hours 45 minutes and not 3 minutes and 45 seconds for example-- another reason why I read everything as `TEXT`. For the csv, in cases of crashes or re-runs, I did a complete refresh because the primary key of the raw.catalog_tracks table is essentially the index of the row; it cannot be a combination of artist and song because they are duplicates for that combination but the row itself is not duplicated. DuckDB reads in parallel so the row numbers aren't guaranteed to be assigned the same way on every run and ON CONFLICT on row number would've either duplicated entire rows' data or dropped the rows completely.

## Fetching from ListenBrainz
A sample of the ListenBrainz payload can be found at data/sample/payload.json, the other difference being there are multiple "listens" in one payload for each user. I chose Python and psycopg to ingest the API payloads because DuckDB would've guessed one fixed structure for all listens and added empty fields to listens that didn't have them, which changes the raw data.

Due to the aforementioned heavy load from the BTS influx (see 002-data-sources.md), I sent the API requests with a header that includes my username and email that I signed up with ListenBrainz with, did retries with both 10 second and incremental backoffs based on how rate limit remaining and when the rate limit resets. Without them, I got a bot-check page: a 200 status with HTML, caught by checking Content-Type. I did atomic writes with a temp file that was renamed to user_name.json if the json dump was successful (data not `None`).


# Results

### Users by origin
| Origin | User Counts | 
|---|---|
| listenbrainz | 141 |
| simulated    | 5,000 |

### Top countries:
|Country | User Counts (%) |
|---|---|
| US | 1,579  (30.7%) |
| GB | 541  (10.5%) |
| CA | 456  (8.9%) |
| DE | 385  (7.5%) |
| CN | 318  (6.2%) |

### Plans:
| Plan | User Counts (%) |
|---|---|
| Free | 1,536  (29.9%) |
|  Premium | 2,569  (50.0%) |
|  Premium_Family | 1,036  (20.2%) |