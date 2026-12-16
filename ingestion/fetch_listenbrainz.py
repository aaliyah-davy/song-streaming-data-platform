import json, sys, requests, os, time
from dotenv import load_dotenv
from pathlib import Path
from datetime import date
from urllib.parse import quote
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

def get_listens(session, username, ROOT, count=100):
    try:
        response = session.get(
            url = f'{ROOT}/1/user/{quote(username, safe="")}/listens',
            params={'count': count},
            timeout=30
        )
        response.raise_for_status()
        if not response.headers.get('Content-Type', '').startswith('application/json'):
            print(f'Not JSON for {username}: status {response.status_code}, '
                  f'Content-Type {response.headers.get("Content-Type")!r}')
            time.sleep(10)
            return None
        try:
            data = response.json()
        except ValueError:
            print(f'Unexpected response for {username}: status {response.status_code}, '
                  f'body starts with {response.text[:100]!r}')
            return None
        print(f'Fetched payload for {username}')
        return response, data

    except requests.exceptions.HTTPError as e:
        if e.response is not None and e.response.status_code == 404:
            print(f'User not found: {username}')
        else:
            print(f'HTTP error for {username} after retries: {e}')
    except requests.exceptions.RequestException as e:
        print(f'Request failed for {username} after retries: {e}')


if __name__ == "__main__":
    ROOT = 'https://api.listenbrainz.org'

    load_dotenv()
    TOKEN = os.getenv('LISTENBRAINZ_TOKEN')
    LISTENBRAINZ_USERNAME = os.getenv('LISTENBRAINZ_USERNAME')
    LISTENBRAINZ_SIGNUP_EMAIL = os.getenv('LISTENBRAINZ_SIGNUP_EMAIL')

    if not (TOKEN and LISTENBRAINZ_USERNAME and LISTENBRAINZ_SIGNUP_EMAIL):
        sys.exit('Missing a LISTENBRAINZ_ setting in .env')

    retry_strategy = Retry(
        total=3,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=['GET'],
        respect_retry_after_header=True,
    )

    adapter = HTTPAdapter(max_retries=retry_strategy)

    session = requests.Session()
    session.mount('https://', adapter)
    session.headers.update({'Authorization': f'Token {TOKEN}',
                            'User-Agent': f'{LISTENBRAINZ_USERNAME}/0.1 ({LISTENBRAINZ_SIGNUP_EMAIL})'})

    ROOT_DIR = Path(__file__).resolve().parent.parent
    out_dir = ROOT_DIR / 'data/raw/listenbrainz/api' / str(date.today())
    out_dir.mkdir(parents=True, exist_ok=True)

    with open(ROOT_DIR / 'data/raw/listenbrainz/users.txt', 'r', encoding='utf-8') as f:
        usernames = [line.strip() for line in f if line.strip()]


    for username in usernames:
        out_file = out_dir / f'{quote(username, safe="")}.json'
        if out_file.exists(): 
            continue

        result = get_listens(session, username, ROOT)
        time.sleep(2)
        if result is None:
            continue
        response, data = result

        tmp_file = out_file.with_suffix('.tmp')
        with open(tmp_file, 'w', encoding='utf-8') as out:
            json.dump(data, out, ensure_ascii=False, indent=2)
        tmp_file.replace(out_file)

        
        remaining = int(response.headers.get('X-RateLimit-Remaining', 1))
        reset_in = float(response.headers.get('X-RateLimit-Reset-In', 1))
        if remaining <= 1:
            time.sleep(reset_in)
        

