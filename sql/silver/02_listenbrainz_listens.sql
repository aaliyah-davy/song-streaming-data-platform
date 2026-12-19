DROP MATERIALIZED VIEW IF EXISTS silver.listens;

CREATE MATERIALIZED VIEW silver.listens AS 
WITH listens_extracted AS (
    SELECT 
        user_id,
        ll.loaded_at,
        TO_TIMESTAMP(listened_at) AS listened_at,
        recording_msid,
        clean_text(payload -> 'track_metadata' ->> 'artist_name') AS cleaned_artist_name,
        clean_text(payload -> 'track_metadata' ->> 'track_name') AS cleaned_track_name,
        clean_text(payload -> 'track_metadata' ->> 'release_name') AS cleaned_release_name
    FROM raw.listenbrainz_listens ll
    INNER JOIN raw.listenbrainz_user_map um
        ON ll.user_name=um.user_name
),
matched_values AS (
    SELECT 
        user_id, 
        le.loaded_at,
        listened_at,
        recording_msid,
        cleaned_artist_name,
        cleaned_track_name,
        cleaned_release_name,
        track_id,
        ROW_NUMBER() OVER (
            PARTITION BY user_id, listened_at, recording_msid 
            ORDER BY 
                CASE WHEN le.cleaned_release_name = t.cleaned_album THEN 0 ELSE 1 END,
                source_row 
                ASC
            ) AS rn
    FROM listens_extracted le
    LEFT JOIN silver.tracks t 
        ON le.cleaned_artist_name = t.cleaned_artist
        AND le.cleaned_track_name = t.cleaned_song
)
SELECT 
    user_id, 
    loaded_at,
    listened_at,
    recording_msid,
    cleaned_artist_name,
    cleaned_track_name,
    cleaned_release_name,
    track_id
FROM matched_values
WHERE rn = 1;

CREATE UNIQUE INDEX listens_key_idx ON silver.listens (user_id, listened_at, recording_msid);
CREATE INDEX listens_track_id_idx ON silver.listens (track_id);