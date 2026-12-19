from fastapi.testclient import TestClient
from services.catalog.main import app

client = TestClient(app)

def test_health():
    assert client.get('/health').status_code == 200

def test_limit_respected():
    ret = client.get('/artists', params={'limit': 5})
    assert ret.status_code == 200
    assert len(ret.json()) == 5

def test_limit_too_big_rejected():
    assert client.get('/tracks', params={'limit': 5000}).status_code == 422

def test_limit_misspelled():
    assert client.get('/tracks', params={'limt': 100}).status_code == 422

def test_listens_oldest_first():
    rets = client.get('/users', params={'limit': 100}).json()
    user_id = [ret['user_id'] for ret in rets if ret['origin']=='listenbrainz'][0]

    rets = client.get(f'/users/{user_id}/listens')
    assert rets.status_code == 200

    listens = rets.json()
    times_listened = [x['listened_at'] for x in listens]
    assert times_listened != []
    assert times_listened == sorted(times_listened)

def test_both_origins():
    rets = []
    for offset in [0,1000, 2000, 3000, 4000, 5000]:
        rets += client.get('/users', params={'limit':1000, 'offset':offset}).json()

    origins = sorted(list(set([ret['origin'] for ret in rets])))
    assert origins == ['listenbrainz', 'simulated']
