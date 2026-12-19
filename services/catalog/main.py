import os, psycopg

from datetime import datetime
from dotenv import load_dotenv
from typing import Annotated
from psycopg.rows import dict_row
from fastapi import Depends, FastAPI, HTTPException, Path, Query
from pydantic import BaseModel, Field

load_dotenv()
POSTGRES_USER = os.getenv('POSTGRES_USER')
POSTGRES_PASSWORD = os.getenv('POSTGRES_PASSWORD')
POSTGRES_DB = os.getenv('POSTGRES_DB')
POSTGRES_PORT = os.getenv('POSTGRES_PORT')
POSTGRES_HOST = os.getenv('POSTGRES_HOST')

conninfo = f'dbname={POSTGRES_DB} user={POSTGRES_USER} password={POSTGRES_PASSWORD} host={POSTGRES_HOST} port={POSTGRES_PORT}'

app = FastAPI(title='Silver Views')

def get_conn():
    with psycopg.connect(conninfo, row_factory=dict_row) as conn:
        yield conn

Conn = Annotated[psycopg.Connection, Depends(get_conn)]

class Page(BaseModel):
    model_config = {'extra': 'forbid'}
    limit: int = Field(100, ge=1, le=1000)
    offset: int = Field(0, ge=0)

PageQuery = Annotated[Page, Query()]

class Tracks(BaseModel):
    track_id: str
    artist: str
    song: str
    cleaned_song: str
    album: str | None
    cleaned_album: str | None
    genre: str | None
    duration_ms: int | None
    similar_artist_1: str
    similar_song_1: str | None
    similar_artist_2: str
    similar_song_2: str | None
    similar_artist_3: str
    similar_song_3: str | None

class Artists(BaseModel):
    artist: str
    similar_artist_1: str
    similar_artist_2: str
    similar_artist_3: str

class Users(BaseModel):
     user_id: str
     origin: str
     home_country: str
     plan_tier: str

class UserListens(BaseModel):
    user_id: str
    listened_at: datetime
    recording_msid: str
    cleaned_artist_name: str
    cleaned_track_name: str
    cleaned_release_name: str | None
    track_id: str | None
    duration_ms: int | None


@app.get('/health')
def health():
    try:
        with psycopg.connect(conninfo) as conn:
            conn.execute('SELECT 1')
    except psycopg.OperationalError:
        raise HTTPException(status_code=503, detail='database unavailable')
    return {'status': 'ok'}

@app.get('/tracks')
def list_track(
       conn: Conn, 
       page: PageQuery, 
       ) -> list[Tracks]:
       return conn.execute(
            '''
                SELECT
                    track_id,
                    artist,
                    song,
                    cleaned_song,
                    album,
                    cleaned_album,
                    duration_ms,
                    genre,
                    similar_artist_1,
                    similar_song_1,
                    similar_artist_2,
                    similar_song_2,
                    similar_artist_3,
                    similar_song_3
                FROM silver.tracks
                ORDER BY track_id
                LIMIT %s OFFSET %s
            ''',
            (page.limit, page.offset)).fetchall()

@app.get('/artists')
def list_artists(conn: Conn, page: PageQuery) -> list[Artists]:
       return conn.execute(
            '''
                SELECT DISTINCT ON (artist)
                    artist,
                    similar_artist_1,
                    similar_artist_2,
                    similar_artist_3
                FROM silver.tracks
                ORDER BY artist, track_id
                LIMIT %s OFFSET %s
            ''',
            (page.limit, page.offset)).fetchall()

@app.get('/users')
def list_users(conn: Conn, page: PageQuery) -> list[Users]:
       return conn.execute(
            '''
                SELECT
                    user_id,
                    origin,
                    home_country,
                    plan_tier
                FROM raw.users
                ORDER BY user_id
                LIMIT %s OFFSET %s
            ''',
            (page.limit, page.offset)).fetchall()

@app.get('/users/{user_id}/listens')
def list_user_listens(conn: Conn, 
              page: PageQuery,
              user_id: Annotated[str, Path(min_length=1)],
              ) -> list[UserListens]:
       return conn.execute(
            '''
                SELECT
                    user_id,
                    listened_at,
                    recording_msid,
                    cleaned_artist_name,
                    cleaned_track_name,
                    cleaned_release_name,
                    sl.track_id,
                    duration_ms
                FROM silver.listens sl
                LEFT JOIN silver.tracks st
                    ON sl.track_id=st.track_id
                WHERE user_id = %s
                ORDER BY listened_at, recording_msid
                LIMIT %s OFFSET %s
            ''',
            (user_id, page.limit, page.offset)).fetchall()