DROP MATERIALIZED VIEW IF EXISTS silver.users CASCADE;

CREATE MATERIALIZED VIEW silver.users AS
SELECT
    user_id,
    origin,
    home_country,
    plan_tier,
    signup_date,
    loaded_at
FROM raw.users;

CREATE UNIQUE INDEX user_id_idx ON silver.users (user_id);
