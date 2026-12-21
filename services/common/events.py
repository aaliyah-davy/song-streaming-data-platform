from uuid import UUID
from typing import Annotated, Literal
from pydantic import BaseModel, Field, AwareDatetime, TypeAdapter

class EventBaseModel(BaseModel):
    model_config = {'extra': 'forbid'}

    event_id: UUID
    schema_version: Literal[1]
    event_time: AwareDatetime
    user_id: Annotated[str, Field(pattern=r"^u_(lb|sim)_[a-zA-Z0-9]+$")]
    origin: Literal['listenbrainz', 'simulated']

class PlayStarted(EventBaseModel):
    event_type: Literal['play_started']
    play_id: Annotated[str, Field(min_length=1)]
    track_id: Annotated[str, Field(min_length=1)]

class PlayEnded(EventBaseModel):
    event_type: Literal['play_ended']
    play_id: Annotated[str, Field(min_length=1)]
    track_id: Annotated[str, Field(min_length=1)]
    ms_played: Annotated[int, Field(ge=0)]
    end_reason: Literal['skipped', 'finished', 'unknown']

class TrackLiked(EventBaseModel):
    event_type: Literal['track_liked']
    track_id: Annotated[str, Field(min_length=1)]


Event = Annotated[PlayStarted | PlayEnded | TrackLiked, Field(discriminator='event_type')]

event_adapter = TypeAdapter(Event)


# Write docs/events.md with one example JSON per event type.

# Tests (tests/test_events.py), using pytest.mark.parametrize: each example passes; 
# broken versions fail (missing event_id, 
# 
# negative ms_played, 
# unknown event_type, 
# event_time without a timezone).
