import random, uuid, pytest

from services.simulator.simulate_events import simulated_batch, replay_batch, manage_cursor, inject_problems
from datetime import datetime, timedelta, timezone
from services.common.events import event_adapter, PlayStarted, PlayEnded, TrackLiked
from argparse import Namespace
from pydantic import ValidationError


user_ids = ['u_sim_00061', 'u_sim_00062', 'u_sim_00063', 'u_sim_00064', 'u_sim_00065']

dt = datetime(2026, 12, 10, 0, 0, tzinfo=timezone.utc)
base_current_time = int(dt.timestamp() * 1000)

# (Test) User's Start Date: anywhere between 12/10/2026 and 12/12/2026 (1 hour increments from 12/10/2026)
end_delta = int(timedelta(days=2).total_seconds() * 1000)
step = int(timedelta(hours=1).total_seconds() * 1000)
current_times = list(range(base_current_time, base_current_time+end_delta, step))

test_track_info = [
                    ('000021b6dd308b17df21ac69ccbeb2cd', 268000), 
                    ('000021b6dd308b17df21ac69ccbeb2cd', 268000),
                    ('000021b6dd308b17df21ac69ccbeb2cd', 268000),
                    ('000021b6dd308b17df21ac69ccbeb2cd', 268000),
                    ('000021b6dd308b17df21ac69ccbeb2cd', 268000),
                    ('000021b6dd308b17df21ac69ccbeb2cd', 268000),
                    ('0000351f607d45385711d18708abea7f', 198000),
                    ('0000351f607d45385711d18708abea7f', 198000),
                    ('0000351f607d45385711d18708abea7f', 198000),
                    ('0000351f607d45385711d18708abea7f', 198000),
                    ('000062fd00312bf23ed39887b52b3d19', 214000),
                    ('000062fd00312bf23ed39887b52b3d19', 214000),
                    ('00007c2bf2c5f18d5b9a7c1cf89a36dc', 231000),
                    ('0000949e3bc703aef639eaa0fc8755d5', 294000),
                    ('0000b538a5d546fd43e8d04aea0530cc', 288000),
                    ('0000c7ae444ee13f6591cbe878f3548b', 280000),
                    ('000119dc60ce846d1d7c72bf0fcdeaf3', 264000),
                    ('00011e6f4da93070ecd0e0f57120da67', 464000),
                    ('00042e6e07494e76745e371add3df4cc', 226000),
                    ('00044c26506c4c205663af0872347bd1', 176000),
                    ('00058084523c5f8443eae7a87cabe09a', 217000),
                    ('000585c835f28364d4924fee79c62d29', 229000),
                    ('00058e9bd246c7482667ffcc40b495f1', 171000),
                    ('0005b067684e442ffdd8ee8f218a1b9a', 108000),
                    ('0007cc19cf8adef842e6e91ba111cd11', 229000)
                    ]

lb_sample = [
    {
        "user_id": "u_lb_052e6d2085",
        "listened_at": "2026-12-12T23:40:21Z",
        "recording_msid": "2706e4fd-42d6-4bc3-9f55-86b1e8200dd6",
        "cleaned_artist_name": "mark morton,chester bennington",
        "cleaned_track_name": "cross off",
        "cleaned_release_name": "anesthetic",
        "track_id": "5625b2196934d189a3c7377e9088d69c",
        "duration_ms": 253000
    },
    {
        "user_id": "u_lb_052e6d2085",
        "listened_at": "2026-12-12T23:52:07Z",
        "recording_msid": "468cb2f1-61d6-46fd-94b7-fef89816c1f3",
        "cleaned_artist_name": "michael jackson",
        "cleaned_track_name": "beat it",
        "cleaned_release_name": "thriller 25 super deluxe edition",
        "track_id": "2ac68a54028b0bb2a66f3b32301112f5",
        "duration_ms": 258000
    },
    {
        "user_id": "u_lb_052e6d2085",
        "listened_at": "2026-12-12T23:57:02Z",
        "recording_msid": "55487d38-b233-45e8-b806-f66cc906d3c7",
        "cleaned_artist_name": "michael jackson",
        "cleaned_track_name": "billie jean",
        "cleaned_release_name": "thriller 25 super deluxe edition",
        "track_id": "837c50ddfc733cce8671965f6c0b5102",
        "duration_ms": 294000
    },
    {
        "user_id": "u_lb_052e6d2085",
        "listened_at": "2026-12-13T00:04:02Z",
        "recording_msid": "e5ef1297-50c8-4579-b599-28fadde7b1da",
        "cleaned_artist_name": "michael jackson",
        "cleaned_track_name": "dangerous",
        "cleaned_release_name": "dangerous",
        "track_id": "dc743d15839809f62c155539afcea437",
        "duration_ms": 239000
    },
    {
        "user_id": "u_lb_052e6d2085",
        "listened_at": "2026-12-13T00:30:07Z",
        "recording_msid": "483ae044-cf55-40e6-9721-37a6c0f9f31b",
        "cleaned_artist_name": "michael jackson",
        "cleaned_track_name": "thriller",
        "cleaned_release_name": "thriller 25 super deluxe edition",
        "track_id": "0ad78ea8e4d9a3e8d5c121e32faed57d",
        "duration_ms": 294000
    },
    {
        "user_id": "u_lb_052e6d2085",
        "listened_at": "2026-12-13T00:33:59Z",
        "recording_msid": "27fc74c7-0c5b-4832-8be1-6abb7d96db43",
        "cleaned_artist_name": "mike shinoda",
        "cleaned_track_name": "over again",
        "cleaned_release_name": "post traumatic ep",
        "track_id": "3df0a08f74dc1e266723b31559a0237c",
        "duration_ms": 230000
    },
    {
        "user_id": "u_lb_052e6d2085",
        "listened_at": "2026-12-13T00:36:14Z",
        "recording_msid": "56160d39-35ad-43e1-99fe-05a24af011c4",
        "cleaned_artist_name": "mike shinoda",
        "cleaned_track_name": "place to start",
        "cleaned_release_name": "post traumatic ep",
        "track_id": "b79adea8ca9372e74253414ebc040bc7",
        "duration_ms": 133000
    },
    {
        "user_id": "u_lb_052e6d2085",
        "listened_at": "2026-12-13T00:38:41Z",
        "recording_msid": "a9cc2bf0-2e98-4f88-8b82-7c7d667c66e7",
        "cleaned_artist_name": "mindless self indulgence",
        "cleaned_track_name": "stupid mf",
        "cleaned_release_name": "you'll rebel to anything (expanded and remastered 2008)",
        "track_id": "0a1f444e2a67f4bce2fd29087cba3c2f",
        "duration_ms": 144000
    },
    {
        "user_id": "u_lb_052e6d2085",
        "listened_at": "2026-12-13T00:42:26Z",
        "recording_msid": "ca5a4125-f06d-4016-bc29-d705c44845d4",
        "cleaned_artist_name": "motionless in white",
        "cleaned_track_name": "voices",
        "cleaned_release_name": "graveyard shift",
        "track_id": "1f90308e3c77e6bdb90443b3ba880298",
        "duration_ms": 224000
    },
    {
        "user_id": "u_lb_052e6d2085",
        "listened_at": "2026-12-13T00:56:07Z",
        "recording_msid": "bb118ba9-cf25-45ca-b647-5c013c47f93f",
        "cleaned_artist_name": "ne-yo",
        "cleaned_track_name": "closer",
        "cleaned_release_name": "year of the gentleman (bonus track edition)",
        "track_id": "f31dcab70c0447cfcb37eb19c443e647",
        "duration_ms": 234000
    }
]
track_info = [(listen['track_id'],listen['duration_ms'],listen['listened_at']) for listen in lb_sample]

event_type_model = {
    'play_started': PlayStarted,
    'play_ended': PlayEnded,
    'track_liked': TrackLiked
}

def test_expected_type_sim():
    random.seed(0)
    user_id = random.choice(user_ids)
    payloads = []
    session_cnt = 0
    while not any(payload.get('event_type')=='track_liked' for payload in payloads) and session_cnt < 50:
        payloads = simulated_batch([], user_id, current_times, test_track_info)
        session_cnt += 1
    for payload in payloads:
        event_type = payload.get('event_type')
        expected_model = event_type_model[event_type]

        result = event_adapter.validate_python(payload)

        assert isinstance(result, expected_model)


def test_same_ids_sim():
    random.seed(1)
    user_id = random.choice(user_ids)
    payloads = []
    session_cnt = 0
    while not any(payload.get('event_type')=='track_liked' for payload in payloads) and session_cnt < 50:
        payloads = simulated_batch([], user_id, current_times, test_track_info)
        session_cnt += 1
    for payload in payloads:
        if payload.get('event_type') == 'play_started':
            play_started = payload
            i = 0
        elif payload.get('event_type') == 'play_ended':
            play_ended = payload
            i += 1
        elif payload.get('event_type') == 'track_liked':
            track_liked = payload
            i += 1

        if i > 0:
            assert play_started.get('play_id') == play_ended.get('play_id')

        if i == 2:
            assert track_liked.get('track_id') == play_started.get('track_id') == play_ended.get('track_id')


def test_timing_sim():
    random.seed(2)

    user_id = random.choice(user_ids)
    payloads = []
    session_cnt = 0
    while not any(payload.get('event_type')=='track_liked' for payload in payloads) and session_cnt < 50:
        payloads = simulated_batch([], user_id, current_times, test_track_info)
        session_cnt += 1

    track_dict = dict(test_track_info)
    for payload in payloads:
        if payload.get('event_type') == 'play_started':
            play_started = payload
            i = 0
        elif payload.get('event_type') == 'play_ended':
            play_ended = payload
            i += 1
        elif payload.get('event_type') == 'track_liked':
            track_liked = payload
            i += 1 

        if i > 0:
            payload_track_id = play_started.get('track_id')
            duration_ms = track_dict[payload_track_id]

            play_started_datetime = datetime.fromisoformat(play_started.get('event_time'))
            play_ended_datetime = datetime.fromisoformat(play_ended.get('event_time'))

            play_started_ms = round(play_started_datetime.timestamp() * 1000)
            play_ended_ms = round(play_ended_datetime.timestamp() * 1000)

            assert play_ended_ms <= (play_started_ms + duration_ms)

            expected_ms_played = play_ended_ms - play_started_ms
            assert expected_ms_played == play_ended.get('ms_played')

        if i == 2:
            track_liked_datetime = datetime.fromisoformat(track_liked.get('event_time'))

            assert track_liked_datetime >= play_started_datetime
            assert track_liked_datetime <= play_ended_datetime


def test_expected_type_lb():
    user_id = 'u_lb_052e6d2085'
    payloads = []
    payloads = replay_batch([], user_id, track_info, 10)
    for payload in payloads:
        event_type = payload.get('event_type')
        expected_model = event_type_model[event_type]

        result = event_adapter.validate_python(payload)

        assert isinstance(result, expected_model)


def test_same_ids_lb():
    user_id = 'u_lb_052e6d2085'
    payloads = replay_batch([], user_id, track_info, 10)
    for payload in payloads:
        if payload.get('event_type') == 'play_started':
            play_started = payload
            i = 0
        elif payload.get('event_type') == 'play_ended':
            play_ended = payload
            i += 1
        elif payload.get('event_type') == 'track_liked':
            track_liked = payload
            i += 1

        if i > 0:
            assert play_started.get('play_id') == play_ended.get('play_id')

        if i == 2:
            assert uuid.UUID(play_started.get('play_id')).int % 10 == 0
            assert track_liked.get('track_id') == play_started.get('track_id') == play_ended.get('track_id')



def test_timing_lb():
    user_id = 'u_lb_052e6d2085'
    payloads = []
    payloads = replay_batch([], user_id, track_info, 9)
    duration_ms_list = [duration_ms for _,duration_ms,_ in track_info]
    listened_at_list = [datetime.fromisoformat(listened_at) for _,_,listened_at in track_info]
    for payload in payloads:
        if payload.get('event_type') == 'play_started':
            play_started = payload
            i = 0
        elif payload.get('event_type') == 'play_ended':
            play_ended = payload
            i += 1
        elif payload.get('event_type') == 'track_liked':
            track_liked = payload
            i += 1 

        if i > 0:
            play_started_datetime = datetime.fromisoformat(play_started.get('event_time'))
            idx = listened_at_list.index(play_started_datetime)
            duration_ms = duration_ms_list[idx]
            listened_at_datetime = listened_at_list[idx]

            play_ended_datetime = datetime.fromisoformat(play_ended.get('event_time'))

            ms_played = play_ended.get('ms_played')

            listened_at_ms = round(listened_at_datetime.timestamp() * 1000)
            play_started_ms = round(play_started_datetime.timestamp() * 1000)
            play_ended_ms = round(play_ended_datetime.timestamp() * 1000)

            assert listened_at_ms == play_started_ms

            if listened_at_list[idx+1:]:
                next_listened_at_dt = listened_at_list[idx+1]
                next_listened_at_ms = round(next_listened_at_dt.timestamp() * 1000)
                temp_ms_played = next_listened_at_ms - listened_at_ms
                if duration_ms < temp_ms_played:
                    assert ms_played == duration_ms
                else:
                    assert  temp_ms_played == ms_played
            else:
                end_reason = play_ended.get('end_reason')
                if end_reason == 'skipped':
                    assert ms_played <= 0.8*duration_ms
                elif end_reason == 'finished':
                    assert ms_played >= 0.8*duration_ms

            assert play_ended_ms <= (play_started_ms + duration_ms)

            expected_ms_played = play_ended_ms - play_started_ms
            assert expected_ms_played == play_ended.get('ms_played')

        if i == 2:
            track_liked_datetime = datetime.fromisoformat(track_liked.get('event_time'))

            assert track_liked_datetime >= play_started_datetime
            assert track_liked_datetime <= play_ended_datetime


def test_cursor():
    random.seed(0)
    user_id = 'u_lb_052e6d2085'
    lb_cursors = {}
    payloads = []
    lb_listens = {user_id: track_info}
    while True:
        ret_track_info, cursor, n_tracks_chosen = manage_cursor(user_id, lb_listens, lb_cursors)
        if ret_track_info == []:
            break
        payloads = replay_batch(payloads, user_id, ret_track_info, n_tracks_chosen)

        lb_cursors[user_id] = cursor

    listened_at_list = [datetime.fromisoformat(listened_at) for _,_,listened_at in track_info]
    play_started_time = []
    cnt = 0
    for payload in payloads:
        if payload.get('event_type') == 'play_started':
            play_started = payload
            cnt += 1
            play_started_time += [datetime.fromisoformat(play_started.get('event_time'))]

    assert cnt == len(track_info)
    assert play_started_time == listened_at_list

def test_repeats():
    user_id = 'u_lb_052e6d2085'
    random.seed(1)
    lb_cursors = {}
    payloads = []
    payloads_repeat = []
    lb_listens = {user_id: track_info}
    while True:
        ret_track_info, cursor, n_tracks_chosen = manage_cursor(user_id, lb_listens, lb_cursors)
        if ret_track_info == []:
            break
        payloads = replay_batch(payloads, user_id, ret_track_info, n_tracks_chosen)

        lb_cursors[user_id] = cursor

    random.seed(2)
    lb_cursors = {}
    while True:
        ret_track_info, cursor, n_tracks_chosen = manage_cursor(user_id, lb_listens, lb_cursors)
        if ret_track_info == []:
            break
        payloads_repeat = replay_batch(payloads_repeat, user_id, ret_track_info, n_tracks_chosen)

        lb_cursors[user_id] = cursor

    ps_event_ids = []
    pe_event_ids = []
    tl_event_ids = []
    for payload in payloads:
        if payload.get('event_type') == 'play_started':
            play_started = payload
            ps_event_ids += [play_started.get('event_id')]
        elif payload.get('event_type') == 'play_ended':
            play_ended = payload
            pe_event_ids += [play_ended.get('event_id')]
        elif payload.get('event_type') == 'track_liked':
            track_liked = payload
            tl_event_ids += [track_liked.get('event_id')]
    
    rpt_ps_event_ids = []
    rpt_pe_event_ids = []
    rpt_tl_event_ids = []
    for payload in payloads_repeat:
        if payload.get('event_type') == 'play_started':
            play_started = payload
            rpt_ps_event_ids += [play_started.get('event_id')]
        elif payload.get('event_type') == 'play_ended':
            play_ended = payload
            rpt_pe_event_ids += [play_ended.get('event_id')]
        elif payload.get('event_type') == 'track_liked':
            track_liked = payload
            rpt_tl_event_ids += [track_liked.get('event_id')]

    assert len(set(ps_event_ids)) == len(ps_event_ids)
    assert sorted(rpt_ps_event_ids) == sorted(ps_event_ids)
    assert sorted(rpt_pe_event_ids) == sorted(pe_event_ids)
    assert sorted(rpt_tl_event_ids) == sorted(tl_event_ids)

def test_injection():
    args = Namespace(duplicate_rate=0.3, late_rate=0.3, malformed_rate=0.3)
    random.seed(1)
    user_id = random.choice(user_ids)
    payloads = []
    logs = []
    session_cnt = 0
    injection_cursor = 0
    while not any(payload.get('event_type')=='track_liked' for payload in payloads) and session_cnt < 50:
        payloads += simulated_batch([], user_id, current_times, test_track_info)
        session_cnt += 1
    batch, logs = inject_problems(args, payloads, injection_cursor, logs)

    assert len(logs) == len(batch)
    for i in range(len(batch)):
        assert logs[i][0] == batch[i]['event_id']

        if logs[i][2] == 'malformed':
            with pytest.raises(ValidationError):
                event_adapter.validate_python(batch[i])
        else:
            event_adapter.validate_python(batch[i])

    unique_ids = {event['event_id'] for event in batch}
    expected_duplicate_count = len(batch) - len(unique_ids)
    log_types = list({log[2] for log in logs})
    duplicates = [log[2] for log in logs if log[2] == 'duplicate']
    assert expected_duplicate_count == len(duplicates)
    assert sorted(['duplicate', 'malformed', 'late', 'normal']) == sorted(log_types)
    
    


    
