CREATE TABLE IF NOT EXISTS raw.catalog_tracks (
    source_row INTEGER PRIMARY KEY,
    loaded_at TIMESTAMPTZ DEFAULT now(),
    artist TEXT NOT NULL,
    song TEXT,
    song_length TEXT NOT NULL,
    genre TEXT NOT NULL,
    album TEXT,
    similar_artist_1 TEXT NOT NULL,
    similar_song_1 TEXT,
    similarity_score_1 FLOAT8 NOT NULL,
    similar_artist_2  TEXT NOT NULL,
    similar_song_2 TEXT,
    similarity_score_2 FLOAT8 NOT NULL,
    similar_artist_3 TEXT NOT NULL,
    similar_song_3 TEXT,
    similarity_score_3 FLOAT8 NOT NULL
);

CREATE TABLE IF NOT EXISTS raw.listenbrainz_listens (
    user_name TEXT NOT NULL,
    loaded_at TIMESTAMPTZ DEFAULT now(),
    listened_at BIGINT NOT NULL,
    recording_msid TEXT NOT NULL,
    payload JSONB NOT NULL,
    PRIMARY KEY (user_name, listened_at, recording_msid)
);