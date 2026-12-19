import duckdb, os, psycopg, json
from pathlib import Path
from dotenv import load_dotenv
from psycopg.types.json import Jsonb

load_dotenv()
POSTGRES_USER = os.getenv('POSTGRES_USER')
POSTGRES_PASSWORD = os.getenv('POSTGRES_PASSWORD')
POSTGRES_DB = os.getenv('POSTGRES_DB')
POSTGRES_PORT = os.getenv('POSTGRES_PORT')
POSTGRES_HOST = os.getenv('POSTGRES_HOST')

ROOT_DIR = Path(__file__).resolve().parent.parent
CSV_FILE = ROOT_DIR / 'data/raw/csv/spotify_dataset.csv'
JSON_FOLDER = ROOT_DIR / 'data/raw/listenbrainz/api'
JSON_FILES = sorted(f for f in JSON_FOLDER.rglob('*.json') if not f.name.startswith('._'))

CSV_COLUMNS = ['Artist(s)','song','Length','Genre','Album',
               'Similar Artist 1','Similar Song 1','Similarity Score 1',
               'Similar Artist 2','Similar Song 2','Similarity Score 2',
               'Similar Artist 3','Similar Song 3','Similarity Score 3']
CSV_COLUMNS = [f'CAST("{col}" AS DOUBLE)' if col.startswith('Similarity Score') else f'"{col}"' for col in CSV_COLUMNS]
CSV_COLUMNS = ', '.join(CSV_COLUMNS)

conninfo = f'dbname={POSTGRES_DB} user={POSTGRES_USER} password={POSTGRES_PASSWORD} host={POSTGRES_HOST} port={POSTGRES_PORT}'

json_sql = '''
        INSERT INTO raw.listenbrainz_listens (user_name, listened_at, recording_msid, payload)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (user_name, listened_at, recording_msid) DO NOTHING;
        '''


def load_csv(CSV_FILE, CSV_COLUMNS, conninfo):
    with duckdb.connect() as con:
        con.execute('INSTALL postgres; LOAD postgres;')
        con.execute(f"ATTACH '{conninfo}' AS pg (TYPE POSTGRES);")

        con.execute('BEGIN TRANSACTION;')
        con.execute('DELETE FROM pg.raw.catalog_tracks;')
        con.execute(f'''
            
            INSERT INTO pg.raw.catalog_tracks (source_row, artist, song, song_length, genre, album, similar_artist_1, similar_song_1, similarity_score_1, similar_artist_2, similar_song_2, similarity_score_2, similar_artist_3, similar_song_3, similarity_score_3)
            SELECT ROW_NUMBER() OVER () AS source_row, {CSV_COLUMNS}
            FROM read_csv(?,all_varchar=True);
            ''', [str(CSV_FILE)])
        con.execute('COMMIT;')
        counts = con.sql("SELECT COUNT(*) FROM pg.raw.catalog_tracks;").limit(1).fetchall()[0][0]
        print(f'Number of rows in raw.catalog_tracks: {counts:,}')
        con.close()


def listens_from_path(path):
    data = json.loads(path.read_text(encoding='utf-8'))
    rows, skipped = [], 0

    for listen in data['payload']['listens']:
        if not all(k in listen for k in ['user_name', 'listened_at', 'recording_msid']):
            skipped += 1
            continue

        rows.append((
            listen['user_name'],
            listen['listened_at'],
            listen['recording_msid'],
            Jsonb(listen),
        ))
    return rows, skipped

def load_json_files(JSON_FILES, json_sql, conninfo):
    with psycopg.connect(conninfo) as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM raw.listenbrainz_listens")
        before = cur.fetchone()[0]

        total_rows = total_skipped = 0
        for JSON_FILE in JSON_FILES:
            rows, skipped = listens_from_path(JSON_FILE)

            cur.executemany(json_sql, rows)
            total_rows += len(rows)
            total_skipped += skipped
            rows_processed = len(rows)

            conn.commit()
            print(f'Finished {JSON_FILE.name} ({rows_processed} rows)')

        cur.execute('SELECT count(*) FROM raw.listenbrainz_listens')
        after = cur.fetchone()[0]

        print(f'files read: {len(JSON_FILES)}')
        print(f'listens in files: {total_rows}')
        print(f'new rows inserted: {after - before}')
        print(f'already loaded: {total_rows - (after - before)}')
        print(f'skipped (missing key fields): {total_skipped}')
        conn.close()

if __name__ == "__main__":
    load_csv(CSV_FILE, CSV_COLUMNS, conninfo)
    load_json_files(JSON_FILES, json_sql, conninfo)
