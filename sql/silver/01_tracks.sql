DROP MATERIALIZED VIEW IF EXISTS silver.tracks CASCADE;

CREATE MATERIALIZED VIEW silver.tracks AS 
WITH catalog_w_cleaned_columns AS (
    SELECT 
        source_row,
        loaded_at,
        artist,
        NULLIF(NULLIF(song, 'nan'), 'Nan') AS song,
        song_length,
        genre,
        NULLIF(NULLIF(album, 'nan'), 'Nan') AS album,
        similar_artist_1,
        NULLIF(NULLIF(similar_song_1, 'nan'), 'Nan') AS similar_song_1,
        similarity_score_1,
        similar_artist_2,
        NULLIF(NULLIF(similar_song_2, 'nan'), 'Nan') AS similar_song_2,
        similarity_score_2,
        similar_artist_3,
        NULLIF(NULLIF(similar_song_3, 'nan'), 'Nan') AS similar_song_3,
        similarity_score_3,
        clean_text(artist) AS cleaned_artist,
        clean_text(NULLIF(NULLIF(song, 'nan'), 'Nan')) AS cleaned_song,
        clean_text(NULLIF(NULLIF(album, 'nan'), 'Nan')) AS cleaned_album
    FROM raw.catalog_tracks
),
cleaned_catalog_track_id AS (
    SELECT
        cwcc.*,
        md5(
            COALESCE(cwcc.cleaned_artist, '') || '|' || 
            COALESCE(cwcc.cleaned_song, '') || '|' || 
            COALESCE(cwcc.cleaned_album, '')
        ) AS track_id 
    FROM catalog_w_cleaned_columns cwcc
    WHERE song is NOT NULL
),
cleaned_catalog_w_row_number AS (
    SELECT
        ccti.*,
        ROW_NUMBER() OVER (PARTITION BY ccti.track_id ORDER BY ccti.source_row ASC) as rn 
    FROM cleaned_catalog_track_id ccti
)
SELECT 
    source_row,
    loaded_at,
    track_id,
    artist,
    cleaned_artist,
    song,
    cleaned_song,
    song_length,
    CASE 
        WHEN song_length ~ '^\d+:\d{2}$' THEN (SPLIT_PART(song_length, ':', 1)::INTEGER * 60000) + 
                                              (SPLIT_PART(song_length, ':', 2)::INTEGER * 1000) 
        ELSE NULL 
    END AS duration_ms,
    genre,
    album,
    cleaned_album,
    similar_artist_1,
    similar_song_1,
    similarity_score_1,
    similar_artist_2,
    similar_song_2,
    similarity_score_2,
    similar_artist_3,
    similar_song_3,
    similarity_score_3
FROM cleaned_catalog_w_row_number
WHERE rn = 1
WITH DATA;

CREATE UNIQUE INDEX track_id_idx ON silver.tracks (track_id);