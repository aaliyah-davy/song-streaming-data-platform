CREATE EXTENSION IF NOT EXISTS unaccent;

CREATE OR REPLACE FUNCTION clean_text(input_column TEXT)
RETURNS TEXT
LANGUAGE plpgsql
STABLE
STRICT
AS $$
DECLARE new_column TEXT;
BEGIN
    new_column := TRIM(REGEXP_REPLACE(REPLACE(input_column, '&', 'and'), '\s+', ' ', 'g'));
    new_column := normalize(
                    REGEXP_REPLACE(normalize(new_column, NFD), '[\u0300-\u036f]', '', 'g'),
                    NFKC);
    new_column := REPLACE(LOWER(new_column), ', ', ',');
    new_column := public.unaccent(new_column);
    RETURN new_column;
END;
$$;
