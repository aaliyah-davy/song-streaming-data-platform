import pytest

from pydantic import ValidationError
from services.common.events import EventBaseModel, PlayStarted, PlayEnded, TrackLiked, event_adapter

@pytest.mark.parametrize(
    ('payload', 'expected_type'),
    [
        pytest.param(
            {'event_type': 'play_started', 'event_id': '47f25fea-8d6d-448b-9312-6c37384ce2cf', 
             'schema_version': 1, 'event_time': '2026-12-13T00:30:07Z', 
             'user_id': 'u_lb_052e6d2085', 'origin':'listenbrainz',
             'play_id': 'nd82mdc39mw39nz3', 'track_id': '0ad78ea8e4d9a3e8d5c121e32faed57d'},
             PlayStarted,
             id='check-type-play-started'
        ),
        pytest.param(
            {'event_type': 'play_ended', 'event_id': '3b52acc2-8259-4e42-ad78-aed2b74e15c7', 
            'schema_version': 1, 'event_time': '2026-12-21T03:46:00+05:30', 
            'user_id': 'u_sim_00061', 'origin':'simulated',
            'play_id': 'jkdk20cn38cnw7cma747cn72f', 'track_id': '000021b6dd308b17df21ac69ccbeb2cd',
            'ms_played': 258000, 'end_reason': 'unknown'},
            PlayEnded,
            id='check-type-play-ended'
        ),
        pytest.param(
            {'event_type': 'track_liked', 'event_id': 'e77bac8d-5a46-4571-a9fd-61301f539b36', 
            'schema_version': 1, 'event_time': '2026-12-10T09:24:41Z', 
            'user_id': 'u_lb_0a1ae06007', 'origin':'listenbrainz', 'track_id': '88102b26088ef50ac90c44a45fd30633'},
            TrackLiked,
            id='check-type-track-liked'
        )
    ]
)

def test_type_match(payload: dict, expected_type: type[EventBaseModel]):
    res = event_adapter.validate_python(payload)
    assert isinstance(res, expected_type)


@pytest.mark.parametrize(
    ('invalid_payload', 'expected_error_type'),
    [
        pytest.param(
            {'event_type': 'play_started', 'event_id': '148a34f7-a17b-4456-9417-bb3cd14273a0', 
             'schema_version': 1, 'event_time': '2026-12-12T10:00:00', 
             'user_id': 'u_lb_0649516a7e', 'origin':'listenbrainz',
             'play_id': 'fomro93opei39l', 'track_id': '35b225da35b7559dc0dd836ceefc7710'},
             'timezone_aware',
             id='missing-timezone-play-started'
        ),
        pytest.param(
            {'event_type': None, 'event_id': '045afece-c698-4964-951d-6246105a7a34', 
            'schema_version': 1, 'event_time': '2026-12-21T03:46:00+05:30', 
            'user_id': 'u_sim_00062', 'origin':'simulated',
            'play_id': 'lwdn4o4noir92-9c', 'track_id': 'e57cf7cb6254fcf4cb543f03c71c5726',
            'ms_played': 693000, 'end_reason': 'skipped'},
            'union_tag_invalid',
            id='null-event-type-play-ended'
        ),
        pytest.param(
            {'event_type': 'play_ended', 'event_id': 'c458f203-fc5c-4fdd-bc78-1522950ebbe1', 
            'schema_version': 1, 'event_time': '2026-12-01T23:16:00+01:00', 
            'user_id': 'u_sim_00062', 'origin':'simulated',
            'play_id': 'xindi9e39fmr94304', 'track_id': 'e57cf7cb6254fcf4cb543f03c71c5726',
            'ms_played': -1, 'end_reason': 'finished'},
            'greater_than_equal',
            id='negative-ms-played-play-ended'
        ),
        pytest.param(
            {'event_type': 'track_liked',
            'schema_version': 1, 'event_time': '2026-12-05T13:31:21Z', 
            'user_id': 'u_lb_0b7afe3f2f', 'origin':'listenbrainz', 'track_id': 'e852c9a16e279a6c33e1815fce4eff4f'},
            'missing',
            id='missing-event-id-track-liked'
        ),
        pytest.param(
            {'event_type': 'play_paused', 'event_id': 'cab1298c-30c8-4750-9042-deccc4ab732d',
            'schema_version': 1, 'event_time': '2026-12-20T17:16:00-05:00', 
            'user_id': 'u_sim_00063', 'origin':'simulated', 'track_id': '00011e6f4da93070ecd0e0f57120da67'},
            'union_tag_invalid',
            id='invalid-event-type'
        ),
        pytest.param(
            {'event_id': 'bc775c53-f100-48d2-8514-82fb0790604c', 
            'schema_version': 1, 'event_time': '2026-12-13T03:39:05Z', 
            'user_id': 'u_lb_61e2c0ba6e', 'origin':'listenbrainz',
            'play_id': 'dowb84nslxnw7egoe8w ', 'track_id': 'd4771bd1bf02a0e6e9182f76a1d456d6',
            'ms_played': 181000, 'end_reason': 'unknown'},
            'union_tag_not_found',
            id='missing-union-key-play-ended'
        )
    ]
)


def test_invalid_events(
    invalid_payload: dict, expected_error_type: str
):
    with pytest.raises(ValidationError) as exc_info:
        event_adapter.validate_python(invalid_payload)

    errors = exc_info.value.errors()
    assert len(errors) == 1
    error = errors[0]
    assert error['type'] == expected_error_type
