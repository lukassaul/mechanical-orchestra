from dataclasses import replace
from math import isclose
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

    def observe(player, direction, previous, rng, *, entering=False, require_hit=False, ambient=None):
        measure = original(
            player, direction, previous, rng, entering=entering,
            require_hit=require_hit, ambient=ambient,
        )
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


def test_borrowing_snaps_to_receiving_grid_and_uses_own_instrument_pitch():
    shaker = PLAYERS[3]
    donor = (MidiEvent(0.25, 42, 100, True), MidiEvent(0.35, 42, 0, False),
             MidiEvent(2.5, 42, 75, True), MidiEvent(2.6, 42, 0, False))
    measure = shaker.choose_measure(PercussionDirection(), {"hi-hat1": donor}, Random(31))
    assert onsets(measure, 0) == (1 / 3, 2.5)
    assert {event.pitch for event in measure} == {82}


def test_straight_and_solo_change_pattern_timing():
    straight = PercussionDirection(solo=1)
    solo = PercussionDirection(solo=10)
    groove = [player for player in PLAYERS if player.bar_chance is None]
    for player in groove:
        measure = player.choose_measure(straight, {}, Random(0))
        assert onsets(measure, 0) == tuple(step / player.pulses_per_bar for step in player.anchors)
        assert player.repeat_length(straight) > player.repeat_length(solo) == 2
    assert {player.first_change(player.repeat_length(solo)) for player in groove} == {1, 2}


def test_18_percussionists_enter_gradually_and_accents_stay_sparse():
    piece = Piece(bars=32)
    composition = Conductor().conduct_percussion(
        piece, PLAYERS, PercussionDirection(), seed=0
    )
    entrances = {}
    for track in composition.tracks:
        take = track.instrumentalist
        first_hit = next(event for event in take.events if event.on)
        entrances[track.name] = int(first_hit.beat // 4) + 1
        active_bars = [
            bar for bar in range(entrances[track.name] - 1, piece.bars)
            if onsets(take.events, bar)
        ]
        assert active_bars[-1] == piece.bars - 1
        if take.player.bar_chance is not None:
            hit_counts = [len(onsets(take.events, bar)) for bar in range(piece.bars)]
            assert max(hit_counts) == 1
            assert len(active_bars) < piece.bars - entrances[track.name] + 1
            assert all(later - earlier <= 4 for earlier, later in zip(active_bars, active_bars[1:]))
        else:
            assert active_bars == list(range(entrances[track.name] - 1, piece.bars))
    assert len(entrances) == 18
    assert {name for name, bar in entrances.items() if bar == 1} == {"hi-hat1", "kick1"}
    assert entrances["vibraslap1"] == 11
    assert entrances["cowbell1"] == 29
    assert len(set(entrances.values())) == 15


def test_toms_share_every_hit_even_when_followers_are_listed_first():
    composition = Conductor().conduct_percussion(
        Piece(bars=32), tuple(reversed(PLAYERS)), PercussionDirection(solo=10), seed=12
    )
    toms = [track.instrumentalist for track in composition.tracks if "-tom" in track.name]
    hit_times = [
        tuple(event.beat for event in take.events if event.on) for take in toms
    ]
    assert len(toms) == 3
    assert {take.events[0].pitch for take in toms} == {41, 45, 50}
    assert hit_times[0] == hit_times[1] == hit_times[2]
    assert len(hit_times[0]) > 5


def test_nine_players_on_each_grid_share_the_same_barlines():
    direction = PercussionDirection(solo=10)
    piece = Piece(bars=32)
    composition = Conductor().conduct_percussion(piece, PLAYERS, direction, seed=3)
    pulse_counts = [track.instrumentalist.player.pulses_per_bar for track in composition.tracks]
    assert sorted(pulse_counts) == [4] * 9 + [6] * 9

    for track in composition.tracks:
        take = track.instrumentalist
        pulses = take.player.pulses_per_bar
        steps = [event.beat * pulses for event in take.events if event.on]
        assert all(isclose(step, round(step), abs_tol=1e-8) for step in steps)

    shaker = PLAYERS[3]
    straight = shaker.choose_measure(PercussionDirection(solo=1), {}, Random(0))
    assert onsets(straight, 0) == tuple(pulse * 4 / 6 for pulse in range(6))
    velocities = [event.velocity for event in straight if event.on]
    assert velocities[0] == velocities[3] > max(velocities[1:3] + velocities[4:])


def test_groove_stays_active_even_if_every_anchor_would_be_missed():
    player = replace(PLAYERS[0], miss_chance=1)
    composition = Conductor().conduct_percussion(
        Piece(bars=8), (player,), PercussionDirection(solo=10), seed=12
    )
    events = composition.tracks[0].instrumentalist.events
    assert all(onsets(events, bar) == (0,) for bar in range(8))
