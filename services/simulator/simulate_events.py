import requests, random, uuid, time, argparse, csv, os
import numpy as np

from datetime import datetime, timedelta, timezone
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
CATALOG_URL = os.getenv('CATALOG_URL') # 8000
COLLECTOR_URL = os.getenv('COLLECTOR_URL') # 8001

REPLAY_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_DNS, 'song-streaming-data-platform')
ROOT_DIR = Path(__file__).resolve().parent.parent.parent
logs_file = ROOT_DIR / 'logs/sent_events.csv'
logs_file.parent.mkdir(parents=True, exist_ok=True)


def fetch_lb_listens():
    users_url = f'{CATALOG_URL}/users'
    limit = 1000
    offset = 0
    user_ids = []
    lb_listens = {}
    with requests.Session() as session:
        while True:
            response = session.get(users_url, params={'limit': limit, 'offset': offset})
            response.raise_for_status()
            users = response.json()

            if not users:
                break

            data = [user['user_id'] for user in users if user['origin']=='listenbrainz']

            user_ids += data
            
            if len(users) < limit:
                break

            offset += limit

        lb_listens = {user_id:[] for user_id in user_ids}
        for user_id in user_ids:
            offset = 0
            n_skipped = 0
            while True:
                listens_url = f'{CATALOG_URL}/users/{user_id}/listens'
                response = session.get(listens_url, params={'limit': limit, 'offset': offset})
                response.raise_for_status()
                listens = response.json()

                if not listens:
                    print('user_id:', user_id, '| Skipped tracks:', n_skipped)
                    break

                data = [(listen['track_id'], listen['duration_ms'], listen['listened_at']) \
                        for listen in listens if listen['track_id'] is not None]

                
                lb_listens[user_id] += data
                
                n_skipped += len(listens)-len(data)

                if len(listens) < limit:
                    print('user_id:', user_id, '| Skipped tracks:', n_skipped)
                    break

                offset += limit

    return lb_listens

def fetch_sim_users():
    users_url = f'{CATALOG_URL}/users'
    limit = 1000
    offset = 0
    sim_users = []
    with requests.Session() as session:
        while True:
            response = session.get(users_url, params={'limit': limit, 'offset': offset})
            response.raise_for_status()
            users = response.json()

            if not users:
                break

            data = [user['user_id'] for user in users if user['origin']=='simulated']

            sim_users += data
            
            if len(users) < limit:
                break

            offset += limit
    return sim_users

def fetch_tracks():
    track_url = f'{CATALOG_URL}/tracks'
    limit = 1000
    offset = 0
    tracks_info = []
    with requests.Session() as session:
        while True:
            response = session.get(track_url, params={'limit': limit, 'offset': offset})
            response.raise_for_status()
            tracks = response.json()

            if not tracks:
                break

            data = [(track['track_id'],track['duration_ms']) for track in tracks if track['duration_ms'] is not None]

            tracks_info += data
            
            if len(tracks) < limit:
                break

            offset += limit
    return tracks_info

class ReplayEvent:
    def __init__(self, user_id, track_id, listened_at, schema_version):
        self.user_id = user_id
        self.listened_at = listened_at
        self.play_id = str(uuid.uuid5(REPLAY_NAMESPACE, f'{self.user_id}|{self.listened_at}'))
        self.schema_version = schema_version
        self.track_id = track_id
        self.ms_played = 0
        self.play_started_ms = None
        self.play_started_dt = None

    def play_started(self):
        event_time = datetime.fromisoformat(self.listened_at)
        self.play_started_dt = event_time
        self.play_started_ms = round(event_time.timestamp() * 1000)
        return {
            'event_type': 'play_started', 
            'event_id': str(uuid.uuid5(REPLAY_NAMESPACE, f'{self.user_id}|{self.listened_at}|play_started')), 
            'schema_version': self.schema_version, 
            'event_time': event_time.isoformat(), 
            'user_id': self.user_id, 
            'origin':'listenbrainz',
            'play_id': self.play_id, 
            'track_id': self.track_id
        }

    def play_ended(self, duration_ms, next_listened_at):
        if next_listened_at is not None:
            next_listened_dt = datetime.fromisoformat(next_listened_at)
            next_listened_ms = round(next_listened_dt.timestamp() * 1000)
            temp_ms_played = next_listened_ms - self.play_started_ms

            if temp_ms_played <= duration_ms:
                self.ms_played = temp_ms_played
                if temp_ms_played <= 0.8*duration_ms:
                    end_reason = 'skipped'
                else:
                    end_reason = 'finished'
            else:
                self.ms_played = duration_ms
                end_reason = 'finished'
        else:        
            end_reasons = ['skipped', 'finished']
            end_reason_weights = [0.3, 0.7]
            end_reason = random.choices(end_reasons, weights=end_reason_weights, k=1)[0]
        
            if end_reason == 'skipped':
                durations = [pct*duration_ms for pct in np.arange(0.05, 0.8, 0.05)]
                self.ms_played = int(random.choice(durations))
            elif end_reason == 'finished':
                durations = [pct*duration_ms for pct in np.arange(0.8, 1, 0.01)]
                self.ms_played = int(random.choice(durations))

        event_ms = self.play_started_ms + self.ms_played
        event_time = datetime.fromtimestamp(event_ms / 1000.0, tz=self.play_started_dt.tzinfo).isoformat()

        return {
            'event_type': 'play_ended', 
            'event_id': str(uuid.uuid5(REPLAY_NAMESPACE, f'{self.user_id}|{self.listened_at}|play_ended')), 
            'schema_version': self.schema_version, 
            'event_time': event_time, 
            'user_id': self.user_id, 
            'origin':'listenbrainz',
            'play_id': self.play_id, 
            'track_id': self.track_id,
            'ms_played': self.ms_played, 
            'end_reason': end_reason
        }
    
    def track_liked(self):
        end_ms = self.play_started_ms + self.ms_played
        event_ms = random.randint(self.play_started_ms, end_ms)
        event_time = datetime.fromtimestamp(event_ms / 1000.0, tz=self.play_started_dt.tzinfo).isoformat()
        return {
            'event_type': 'track_liked', 
            'event_id': str(uuid.uuid5(REPLAY_NAMESPACE, f'{self.user_id}|{self.listened_at}|track_liked')), 
            'schema_version': self.schema_version, 
            'event_time': event_time, 
            'user_id': self.user_id, 
            'origin':'listenbrainz', 
            'track_id': self.track_id
        }


class SimPlayEvent:
    def __init__(self, user_id, track_id, current_time, schema_version, random_offset):
        self.user_id = user_id
        self.play_id = str(uuid.uuid4())
        self.schema_version = schema_version
        self.current_time = current_time
        self.track_id = track_id
        self.random_offset = random_offset
        self.ms_played = 0

    def play_started(self):
        event_time = datetime.fromtimestamp(self.current_time / 1000.0, tz=self.random_offset).isoformat()
        return {
            'event_type': 'play_started', 
            'event_id': str(uuid.uuid4()), 
            'schema_version': self.schema_version, 
            'event_time': event_time, 
            'user_id': self.user_id, 
            'origin':'simulated',
            'play_id': self.play_id, 
            'track_id': self.track_id
        }

    def play_ended(self, duration_ms, end_reason):
        if end_reason == 'skipped':
            durations = [pct*duration_ms for pct in np.arange(0.05, 0.8, 0.05)]
            self.ms_played = int(random.choice(durations))
        elif end_reason == 'finished':
            durations = [pct*duration_ms for pct in np.arange(0.8, 1, 0.01)]
            self.ms_played = int(random.choice(durations))

        event_ms = self.current_time + self.ms_played
        event_time = datetime.fromtimestamp(event_ms / 1000.0, tz=self.random_offset).isoformat()

        return {
            'event_type': 'play_ended', 
            'event_id': str(uuid.uuid4()), 
            'schema_version': self.schema_version, 
            'event_time': event_time, 
            'user_id': self.user_id, 
            'origin':'simulated',
            'play_id': self.play_id, 
            'track_id': self.track_id,
            'ms_played': self.ms_played, 
            'end_reason': end_reason
        }

    def track_liked(self):
        end_ms = self.current_time + self.ms_played
        event_ms = random.randint(self.current_time, end_ms)
        event_time = datetime.fromtimestamp(event_ms / 1000.0, tz=self.random_offset).isoformat()
        return {
            'event_type': 'track_liked', 
            'event_id': str(uuid.uuid4()), 
            'schema_version': self.schema_version, 
            'event_time': event_time, 
            'user_id': self.user_id, 
            'origin':'simulated', 
            'track_id': self.track_id
        }


def retrieve_dependencies(tracks_info):
    # Ranked sample of (track_id, duration_ms)
    shuffled_track_info = random.sample(tracks_info, len(tracks_info))
    ranks = [1/pos**1.2 for pos in range(1,len(shuffled_track_info)+1)]
    ranked_track_info = random.choices(shuffled_track_info, weights=ranks, k=len(shuffled_track_info))

    # Start Date: 11/30/2026, to match ListenBrainz listens listened_at dates
    dt = datetime(2026, 11, 30, 0, 0, tzinfo=timezone.utc)
    base_current_time = int(dt.timestamp() * 1000)

    # User's Start Date: anywhere between 11/30/2026 and 12/13/2026 (1 hour increments from 11/30/2026)
    end_delta = int(timedelta(days=14).total_seconds() * 1000)
    step = int(timedelta(hours=1).total_seconds() * 1000)
    current_times = list(range(base_current_time, base_current_time+end_delta, step))

    return current_times, ranked_track_info


def simulated_batch(batch, user_id, current_times, ranked_track_info):
    # Per user: choosing 1-20 tracks from ranked list of tracks
    track_tot_k = random.choice(list(range(1,21)))
    user_track_info = random.choices(ranked_track_info, k=track_tot_k)

    # Choose user Start Datetime
    current_time = random.choice(current_times)
    random_offset = timezone(timedelta(hours=random.randint(-12, 14)))

    end_reasons = ['skipped', 'finished']
    end_reason_weights = [0.3, 0.7]
    
    schema_version = 1
    for track_info in user_track_info:
        track_id, duration_ms = track_info

        event = SimPlayEvent(user_id, track_id, current_time, schema_version, random_offset)

        play_started = event.play_started()

        end_reason = random.choices(end_reasons, weights=end_reason_weights, k=1)[0]
        play_ended = event.play_ended(duration_ms, end_reason)

        if uuid.UUID(event.play_id).int % 10 == 0:
            track_liked = event.track_liked()
        else:
            track_liked = {}

        current_time += event.ms_played

        if track_liked != {}:
            batch += [play_started, play_ended, track_liked]
        else:
            batch += [play_started, play_ended]

    return batch


def manage_cursor(user_id, lb_listens, lb_cursors):
    user_track_info = lb_listens[user_id]

    cursor = lb_cursors.get(user_id)
    if cursor is None:
        cursor = 0

    # Per user: choosing 1-20 tracks from their remaining list of tracks
    n_tracks_chosen = random.choice(list(range(1,21)))
    track_info = user_track_info[cursor:cursor+n_tracks_chosen+1]
    cursor += n_tracks_chosen
    return track_info, cursor, n_tracks_chosen


def replay_batch(batch, user_id, track_info, n_tracks_chosen):
    schema_version = 1
    itr = range(len(track_info)-1)
    if len(track_info) < n_tracks_chosen + 1:
        itr = range(len(track_info))
    for i in itr:
        track_id, duration_ms, listened_at = track_info[i]

        if i < len(track_info) - 1:
            _,_,next_listened_at = track_info[i+1]
        elif i == len(track_info) - 1:
            next_listened_at = None

        event = ReplayEvent(user_id, track_id, listened_at, schema_version)

        play_started = event.play_started()

        play_ended = event.play_ended(duration_ms, next_listened_at)

        if uuid.UUID(event.play_id).int % 10 == 0:
            track_liked = event.track_liked()
        else:
            track_liked = {}

        if track_liked != {}:
            batch += [play_started, play_ended, track_liked]
        else:
            batch += [play_started, play_ended]

    return batch

def log_events(logs):
    logs_file_exists = logs_file.exists()
    with open(logs_file, mode='a', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        if not logs_file_exists:
            writer.writerow(['event_id','event_type','kind','origin'])
        writer.writerows(logs)

def malform_event(event):
    event_type = event.get('event_type')
    malformed_event = dict(event)
    coin = random.random()
    if coin <= 0.2:
        malformed_event.pop('event_type')
    elif coin > 0.2 and coin <= 0.4:
        malformed_event['track_id'] = None
    elif coin > 0.6 and coin <= 0.8:
        malformed_event['event_type'] = 'play_paused'
    else:
        if event_type != 'play_ended':
            no_timezone = datetime.fromisoformat(malformed_event['event_time']).replace(tzinfo=None)
            malformed_event['event_time'] = no_timezone.isoformat()
        else:
            ms_played = malformed_event['ms_played']
            malformed_event['ms_played'] = -ms_played if ms_played != 0 else -1
    return malformed_event

def inject_problems(args, batch, injection_cursor, logs):
    org_temp_batch = batch[injection_cursor:]
    temp_batch = batch[injection_cursor:]

    duplicate_rate = args.duplicate_rate
    late_rate = args.late_rate
    malformed_rate = args.malformed_rate

    len_logs = len(logs)
    logs += [[event.get('event_id'),event.get('event_type'),'normal',event.get('origin')] for event in org_temp_batch]
    for event in list(org_temp_batch):
        if duplicate_rate == 0.0:
            break
        if random.random() < duplicate_rate:
            idx = temp_batch.index(event)
            temp_batch.insert(idx+1, event)
            logs.insert(len_logs+idx+1, [event.get('event_id'),event.get('event_type'),'duplicate',event.get('origin')])

    for event in list(org_temp_batch):
        if late_rate == 0.0:
            break
        if random.random() < late_rate:
            idx = temp_batch.index(event)
            temp_batch.remove(event)
            temp_batch.insert(idx+10, event)
            logs.remove([event.get('event_id'),event.get('event_type'),'normal',event.get('origin')])
            logs.insert(len_logs+idx+10, [event.get('event_id'),event.get('event_type'),'late',event.get('origin')])
            
            org_temp_batch.remove(event)

    for event in list(org_temp_batch):
        if malformed_rate == 0.0:
            break
        if random.random() < malformed_rate:
            idx = temp_batch.index(event)
            malformed_event = malform_event(event)
            temp_batch[idx] = malformed_event

            logs[len_logs+idx] = [event.get('event_id'),event.get('event_type'),'malformed',event.get('origin')]
            
            org_temp_batch.remove(event)

    batch = batch[:injection_cursor] + temp_batch
    return batch, logs



def generate_post_events(args, users, current_times, ranked_track_info, lb_listens):
    events_post_url = f'{COLLECTOR_URL}/events'

    batch = []
    logs = []
    lb_cursors = {}
    injection_cursor = 0
    batch_max = args.batch_max
    ms_delta = int(timedelta(minutes=args.len_runtime).total_seconds() * 1000)
    runtime_end_time = (time.monotonic() * 1000) + ms_delta
    with requests.Session() as session:
        while (time.monotonic() * 1000) < runtime_end_time:

            for user_id in list(users):
                if time.monotonic() * 1000 >= runtime_end_time:
                    break
                if user_id.startswith('u_lb_'):
                    track_info, cursor, n_tracks_chosen = manage_cursor(user_id, lb_listens, lb_cursors)
                    if track_info == []:
                        users.remove(user_id)
                        if not users:
                            break
                        continue
                    batch = replay_batch(batch, user_id, track_info, n_tracks_chosen)

                    lb_cursors[user_id] = cursor


                elif user_id.startswith('u_sim_'):
                    batch = simulated_batch(batch, user_id, current_times, ranked_track_info)

                batch, logs = inject_problems(args, batch, injection_cursor, logs)
                injection_cursor = len(batch)
                while len(batch) >= batch_max:
                    start_time = time.monotonic()

                    response = session.post(events_post_url, json=batch[:batch_max], timeout=10)
                    response.raise_for_status()
                    log_events(logs[:batch_max])

                    end_time = time.monotonic()

                    post_time_delta = end_time - start_time
                    time_sleep = (batch_max / args.events_per_second) - post_time_delta
                    time.sleep(max(0, time_sleep))

                    batch = batch[batch_max:]
                    logs = logs[batch_max:]
                    injection_cursor -= batch_max

            if not users:
                break

        if len(batch) > 0:
            response = session.post(events_post_url, json=batch, timeout=10)
            response.raise_for_status()
            log_events(logs)

def main():
    parser = argparse.ArgumentParser(description='Posting Simulated events to collector.')
    parser.add_argument('-e', '--events-per-second', type=int, default=50, help='How many events per second to post?')
    parser.add_argument('-s', '--seed', type=int, default=42, help='Random choices and samples seed.')
    parser.add_argument('-l', '--len-runtime', type=int, default=10, help='Number of minutes total to generate events and post.')
    parser.add_argument('-b', '--batch-max', type=int, default=50, help='Max batch length.')
    parser.add_argument('-m', '--mode', choices=['simulate', 'replay', 'mixed'], default='simulate', help='Mode of simulator.')

    # Injecting problems for pipeline durability:
    # malformed events go to events.dlq
    # consumer only reads one event per event_id
    # late events are moved further down the batch
    parser.add_argument('-d', '--duplicate-rate', type=float, default=0.0, help='What fraction of events to duplicate (float: 0-1).')
    parser.add_argument('-t', '--late-rate', type=float, default=0.0, help='What fraction of events to delay (float: 0-1).')
    parser.add_argument('-a', '--malformed-rate', type=float, default=0.0, help='What fraction of events to malform (float: 0-1).')


    args = parser.parse_args()

    # Set the seed for reproducibility
    random.seed(args.seed)

    mode = args.mode

    users = []
    if mode != 'simulate':
        lb_listens = fetch_lb_listens()
        users = list(lb_listens.keys())
    if mode != 'replay':
        sim_users = fetch_sim_users()
        users += random.sample(sim_users, len(sim_users))
        tracks_info = fetch_tracks()
        current_times, ranked_track_info = retrieve_dependencies(tracks_info)
    if mode == 'simulate':
        lb_listens = None
    if mode == 'replay':
        current_times = None 
        ranked_track_info = None 
    
    generate_post_events(args, users, current_times, ranked_track_info, lb_listens)

if __name__ == '__main__':
    main()