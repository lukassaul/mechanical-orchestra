from pathlib import Path
from random import Random

from mechanical_orchestra.core import Conductor
from mechanical_orchestra.ensemble2 import create_percussionists
from mechanical_orchestra.instrumentalists.percussion import PercussionDirection, Percussionist
from mechanical_orchestra.musical_material import MidiEvent, Piece


PLAYERS = create_percussionists(Path("unused.sf2"))


def onsets(events, bar):
    start = bar * 4
    return tuple(event.beat - start for event in events
                 if event.on and start <= event.beat < start + 4)


def test_hi_hat_repeats_and_conductor_cues_every_player():
    piece = Piece(bars=20)
    composition = Conductor().conduct_percussion(
        piece, PLAYERS, PercussionDirection(), seed=0
    )
    hat_events = composition.tracks[0].instrumentalist.events
    assert all(onsets(hat_events, bar) == onsets(hat_events, 0) for bar in range(16))
    for track in composition.tracks:
        events = track.instrumentalist.events
        closing_beats = tuple(event.beat for event in events
                              if event.on and event.beat >= piece.total_beats)
        assert closing_beats == tuple(range(piece.total_beats, piece.total_beats + 5))


def test_simultaneous_switches_get_previous_measures(monkeypatch):
    piece = Piece(bars=2)
    received = {}
    original = Percussionist.choose_measure

    def observe(player, direction, previous, rng):
        measure = original(player, direction, previous, rng)
        received.setdefault(player.name, []).append((previous, measure))
        return measure

    monkeypatch.setattr(Percussionist, "choose_measure", observe)
    players = PLAYERS[:2]
    Conductor().conduct_percussion(
        piece, players, PercussionDirection(repeat_bars=1), seed=0
    )
    hat, kick = (received[player.name] for player in players)
    assert hat[0][0] == kick[0][0] == {}
    assert hat[1][0] == {"kick1": kick[0][1]}
    assert kick[1][0] == {"hi-hat1": hat[0][1]}


def test_borrowing_copies_rhythm_and_uses_own_instrument_pitch():
    shaker = PLAYERS[3]
    donor = (MidiEvent(0.25, 42, 100, True), MidiEvent(0.35, 42, 0, False),
             MidiEvent(2.5, 42, 75, True), MidiEvent(2.6, 42, 0, False))
    measure = shaker.choose_measure(PercussionDirection(), {"hi-hat1": donor}, Random(31))
    assert onsets(measure, 0) == (0.25, 2.5)
    assert {event.pitch for event in measure} == {82}


def test_straight_and_solo_change_pattern_timing():
    straight = PercussionDirection(solo=1)
    solo = PercussionDirection(solo=10)
    for player in PLAYERS:
        measure = player.choose_measure(straight, {}, Random(0))
        assert onsets(measure, 0) == tuple(step / 4 for step in player.anchors)
        assert player.repeat_length(straight) > player.repeat_length(solo) == 2
    assert {player.first_change(player.repeat_length(solo)) for player in PLAYERS} == {1, 2}
