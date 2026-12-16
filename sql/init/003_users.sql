CREATE TABLE IF NOT EXISTS raw.users (
    user_id TEXT PRIMARY KEY,
    origin TEXT NOT NULL,
    home_country TEXT NOT NULL,
    plan_tier TEXT NOT NULL,
    signup_date DATE NOT NULL,
    loaded_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS raw.listenbrainz_user_map (
    user_id TEXT PRIMARY KEY,
    user_name TEXT UNIQUE NOT NULL,
    loaded_at TIMESTAMPTZ DEFAULT now()
);