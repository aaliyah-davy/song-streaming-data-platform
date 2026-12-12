#!/usr/bin/env bash

source .env

curl -s -H "Authorization: Token $LISTENBRAINZ_TOKEN" \
  "https://api.listenbrainz.org/1/user/$LISTENBRAINZ_USER/listens?count=5" \
  | python3 -c "
import json, sys
for l in json.load(sys.stdin)['payload']['listens']:
    t = l['track_metadata']
    print(l['listened_at'], '|', t.get('artist_name'), '|', t.get('track_name'), '|', t.get('release_name'))
"

curl -s -H "Authorization: Token $LISTENBRAINZ_TOKEN" \
  "https://api.listenbrainz.org/1/user/$LISTENBRAINZ_USER/listens?count=100" \
  | python3 -c "
import json, sys
from collections import Counter
listens = json.load(sys.stdin)['payload']['listens']
top, info = Counter(), Counter()
for l in listens:
    top.update(l['track_metadata'].keys())
    info.update(l['track_metadata'].get('additional_info', {}).keys())
print('listens checked:', len(listens))
print('track_metadata fields:', dict(top))
print('additional_info fields:', dict(info))
"
