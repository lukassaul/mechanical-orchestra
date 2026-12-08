from dataclasses import replace
from pathlib import Path
from random import Random

from mechanical_orchestra.ambient_sound import AmbientSound
from mechanical_orchestra.core import Conductor
from mechanical_orchestra.instrumentalists.percussion import PercussionDirection
from mechanical_orchestra.musical_material import MidiEvent, Piece
from mechanical_orchestra.take2 import build_take2, create_take2_players
from mechanical_orchestra.take3 import create_melody_players


FONT = Path("unused.sf2")


def test_melody_borrows_a_rhythm_from_earlier_history_in_the_current_key():
    ambient = AmbientSound(4)
    ambient.hear({"hi-hat1": (MidiEvent(0.75, 42, 90, True),)})
    ambient.hear({"snare1": (MidiEvent(2, 38, 90, True),)})
    marimba = replace(create_melody_players(FONT, 0)[0], pitch_weights=(0, 0, 0, 100))

    events = marimba.choose_measure(PercussionDirection(), {}, Random(31), ambient=ambient)

    assert [(event.beat, event.pitch) for event in events if event.on] == [(0.75, 71)]


def test_exact_conductor_notes_override_the_riff_and_are_heard_by_the_ensemble():
    ambient = AmbientSound(4)
    player = create_melody_players(FONT, 4)[0]
    score = (MidiEvent(0.75, 73, 99, True), MidiEvent(1, 73, 0, False))
    composition = Conductor().conduct_percussion(
        Piece(bars=2), [player], PercussionDirection(), seed=0, closing=False,
        unison_opening=True, ambient=ambient, written_measures={(0, player.name): score},
    )

    events = composition.tracks[0].instrumentalist.events
    assert tuple(event for event in events if event.beat < 4) == score
    assert ambient.measures[0][player.name] == score
    assert any(event.on and 4 <= event.beat < 8 for event in events)


def test_take3_returns_up_a_step_with_all_28_players_on_the_final_five_hits():
    melody = create_melody_players(FONT, 4)
    players = create_take2_players(FONT) + melody
    ambient = AmbientSound(4)
    composition, _ = build_take2(
        Conductor(), players, 120, PercussionDirection(), seed=0,
        return_interval=2, ambient=ambient,
    )

    assert len(players) == 28
    assert ambient.tonic == 6
    assert ambient.measures[0]["hi-hat1"][0].beat == 0
    assert len(ambient.measures[-1]) == 28
    for track in composition.tracks[-28:]:
        take = track.instrumentalist
        closing = [event for event in take.events if event.on and event.beat >= 64]
        assert [event.beat for event in closing] == list(range(64, 69))
        if take.player.instrument.drums:
            assert take.player.instrument.pitch_semitones == 2
        else:
            original = next(player for player in melody if player.name == track.name)
            assert {event.pitch for event in closing} == {original.pitches[0] + 2}
            assert take.player.instrument.pitch_semitones == 0


def test_two_bar_hold_suppresses_retriggering_and_releases_at_the_section_boundary():
    ambient = AmbientSound(4)
    violin = create_melody_players(FONT, 4)[-1]
    violin = replace(violin, sustain_weights=(0, 0, 100))
    composition = Conductor().conduct_percussion(
        Piece(bars=3), [violin], PercussionDirection(), seed=0, closing=False, ambient=ambient
    )
    events = composition.tracks[0].instrumentalist.events

    assert [(event.beat, event.on) for event in events] == [
        (0, True), (8, False), (8, True), (12, False)
    ]
    assert [event.on for event in ambient.measures[0][violin.name]] == [True]
    assert [event.on for event in ambient.measures[1][violin.name]] == [False]


def test_written_cue_can_stop_a_hold_and_double_time_stays_short():
    violin = create_melody_players(FONT, 4)[-1]
    violin = replace(violin, sustain_weights=(0, 0, 100))
    written = (MidiEvent(1, 76, 80, True), MidiEvent(2, 76, 0, False))
    composition = Conductor().conduct_percussion(
        Piece(bars=2), [violin], PercussionDirection(), seed=0, closing=False,
        written_measures={(1, violin.name): written},
    )
    events = composition.tracks[0].instrumentalist.events

    assert [(event.beat, event.on) for event in events] == [
        (0, True), (4, False), (5, True), (6, False)
    ]
    solo = violin.choose_measure(PercussionDirection(solo=10, hold_notes=False), {}, Random(0))
    assert all(event.beat < 4 for event in solo)
