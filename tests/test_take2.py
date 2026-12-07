from pathlib import Path

from mechanical_orchestra.core import Conductor
from mechanical_orchestra.instrumentalists.percussion import PercussionDirection
from mechanical_orchestra.take2 import build_take2, create_take2_players


PLAYERS = create_take2_players(Path("unused.sf2"))


def test_take2_cues_the_full_ensemble_and_one_soloist_in_order():
    composition, soloist = build_take2(
        Conductor(), PLAYERS, 120, PercussionDirection(), seed=0
    )
    intro = [track for track in composition.tracks if track.directions[0].instruction == "Sixteenth-note opening"]
    assert [track.name for track in intro] == [player.name for player in PLAYERS]
    assert [track.directions[0].start_seconds for track in intro] == [index / 8 for index in range(21)]
    for track in intro:
        on, off = track.instrumentalist.events
        assert on.on and not off.on and off.beat - on.beat == 0.25

    grooves = [track for track in composition.tracks if track.directions[0].instruction == "Percussion ensemble"]
    assert len(grooves) == 42
    first, second = grooves[:21], grooves[21:]
    assert sorted(track.instrumentalist.player.pulses_per_bar for track in first) == [2] * 3 + [4] * 9 + [6] * 9
    assert all(track.directions[0].start_seconds == 2.625 for track in first)
    assert all(track.directions[0].duration_seconds == 32 for track in first)
    assert all(track.instrumentalist.events[0].on and track.instrumentalist.events[0].beat == 0
               for track in grooves)

    break_tracks = [track for track in composition.tracks if track.directions[0].instruction == "Sequential orchestra hits"]
    assert [track.name for track in break_tracks] == [player.name for player in PLAYERS]
    assert [track.directions[0].start_seconds for track in break_tracks] == [
        35.125 + index / 4 for index in range(21)
    ]
    solo, = [track for track in composition.tracks if track.directions[0].instruction == "Double-time solo"]
    assert solo.name == soloist
    assert solo.directions[0].start_seconds == 40.375
    assert solo.directions[0].duration_seconds == 4
    assert all(any(event.on and beat <= event.beat < beat + 2 for event in solo.instrumentalist.events)
               for beat in range(0, 8, 2))
    assert all(track.directions[0].start_seconds == 44.375 for track in second)


def test_second_groove_and_ending_retune_the_same_percussion_keys():
    composition, _ = build_take2(Conductor(), PLAYERS, 120, PercussionDirection(), seed=1)
    for track, player in zip(composition.tracks[-21:], PLAYERS):
        take = track.instrumentalist
        assert take.player.instrument.pitch_semitones == -2
        assert take.player.pitches == player.pitches
        ending = [(event.beat, event.pitch) for event in take.events if event.on and event.beat >= 64]
        assert ending == [(beat, player.pitches[0]) for beat in range(64, 69)]
