"""Play two full-ensemble grooves with a percussion break between them."""

from __future__ import annotations

import argparse
from dataclasses import replace
from math import ceil, isfinite
from pathlib import Path
from random import Random
from typing import Sequence, cast

from .ambient_sound import AmbientSound
from .core import Composition, Conductor, PerformanceDirection, Track
from .ensemble2 import create_percussionists, resolve_soundfont
from .instrumentalists.percussion import PercussionDirection, Percussionist, PercussionTake
from .instruments.fluidsynth import MidiInstrumentFactory
from .musical_material import MidiEvent, Piece


def create_take2_players(soundfont: Path) -> tuple[Percussionist, ...]:
    drum = MidiInstrumentFactory(soundfont).create("drums")
    two_pulse_players = tuple(
        Percussionist(
            name, drum, (pitch,), (0, 4), repeat_bars=8, initial_bars=offset,
            velocity=90, double_chance=0.15, miss_chance=0.07, offbeat_chance=0.35,
            pulses_per_bar=2,
        )
        for name, pitch, offset in (("bongo1", 61, 3), ("tambourine1", 54, 5), ("clap1", 39, 7))
    )
    ensemble = tuple(replace(player, entrance=0) for player in create_percussionists(soundfont))
    return ensemble + two_pulse_players


def _cue_track(
    player: Percussionist,
    events: tuple[MidiEvent, ...],
    cue: str,
    start_beat: float,
    length_beats: float,
    bpm: float,
    volume: float,
) -> Track:
    recording = Piece(bars=ceil(length_beats / 4), bpm=bpm)
    seconds_per_beat = 60 / bpm
    direction = PerformanceDirection(start_beat * seconds_per_beat, length_beats * seconds_per_beat, cue)
    return Track(player.name, PercussionTake(player, events, recording),
                 [direction], gain=volume * player.gain)


def _hit_line(
    players: Sequence[Percussionist], start: float, spacing: float, cue: str,
    bpm: float, volume: float,
) -> list[Track]:
    tracks = []
    for index, player in enumerate(players):
        on, off = player.closing_hit(0)
        length = min(2, (len(players) - index) * spacing)
        tracks.append(_cue_track(player, (on, replace(off, beat=spacing)), cue,
                                 start + index * spacing, length, bpm, volume))
    return tracks


def _place(section: Composition, start_seconds: float) -> list[Track]:
    return [
        replace(track, directions=[
            replace(cue, start_seconds=cue.start_seconds + start_seconds) for cue in track.directions
        ])
        for track in section.tracks
    ]


def _hear_cues(ambient: AmbientSound, tracks: Sequence[Track], start: float, bpm: float) -> None:
    measures: dict[int, dict[str, list[MidiEvent]]] = {}
    for track in tracks:
        cue = track.directions[0]
        offset = round(4 * (cue.start_seconds * bpm / 60 - start)) / 4
        take = cast(PercussionTake, track.instrumentalist)
        for event in take.events:
            beat = offset + event.beat
            bar = int(beat // 4)
            notes = measures.setdefault(bar, {}).setdefault(track.name, [])
            notes.append(replace(event, beat=beat - 4 * bar))
    for _, measure in sorted(measures.items()):
        ambient.hear({name: tuple(events) for name, events in measure.items()})


def build_take2(
    conductor: Conductor,
    players: Sequence[Percussionist],
    bpm: float,
    direction: PercussionDirection,
    *,
    seed: int,
    return_interval: int = -2,
    ambient: AmbientSound | None = None,
) -> tuple[Composition, str]:
    groove = Piece(bars=16, bpm=bpm)
    intro_spacing = 0.25
    break_spacing = 0.5
    groove_start = len(players) * intro_spacing
    break_start = groove_start + groove.total_beats + 1
    solo_start = break_start + len(players) * break_spacing
    solo_beats = 8
    second_start = solo_start + solo_beats

    intro = _hit_line(players, 0, intro_spacing, "Sixteenth-note opening", bpm, direction.volume)
    if ambient is not None:
        _hear_cues(ambient, intro, 0, bpm)
    first = conductor.conduct_percussion(
        groove, players, direction, seed=seed, closing=False, unison_opening=True, ambient=ambient
    )
    transition = _hit_line(players, break_start, break_spacing, "Sequential orchestra hits",
                           bpm, direction.volume)
    if ambient is not None:
        _hear_cues(ambient, transition, break_start, bpm)

    rng = Random(seed)
    soloist = rng.choice(players)
    solo_player = replace(
        soloist, bar_chance=None, anchors=tuple(range(0, soloist.pulses_per_bar * 4, 4)),
        double_chance=0.25, miss_chance=0.08, offbeat_chance=0.45,
    )
    solo_direction = replace(direction, solo=10, hold_notes=False)
    solo_events = tuple(
        replace(event, beat=offset + event.beat / 2)
        for offset in range(0, solo_beats, 2)
        for event in solo_player.choose_measure(solo_direction, {}, rng, ambient=ambient)
    )

    solo = _cue_track(soloist, solo_events, "Double-time solo", solo_start, solo_beats,
                      bpm, direction.volume)
    if ambient is not None:
        _hear_cues(ambient, [solo], solo_start, bpm)
        ambient.tonic = (ambient.tonic + return_interval) % 12
    second = conductor.conduct_percussion(
        groove, tuple(player.transposed(return_interval) for player in players),
        direction, seed=seed + 1, unison_opening=True, ambient=ambient,
    )
    return Composition([
        *intro, *_place(first, groove_start * 60 / bpm), *transition, solo,
        *_place(second, second_start * 60 / bpm),
    ]), soloist.name


def arrangement_parser(description: str | None, output: str) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--bpm", type=float, default=120, help="Tempo of the four-pulse group")
    parser.add_argument("--seed", type=int, default=0, help="Seed for the grooves and soloist choice")
    parser.add_argument("--solo", type=int, default=5, choices=range(1, 11),
                        help="Straight-to-solo setting for the two full-ensemble sections")
    parser.add_argument("--volume", type=float, default=0.75, help="Mix level from 0 to 1")
    parser.add_argument("--soundfont", type=Path, help="Path to a General MIDI SoundFont")
    parser.add_argument("--output", type=Path, default=Path(output))
    return parser


def main() -> None:
    parser = arrangement_parser(__doc__, "take2.wav")
    args = parser.parse_args()
    try:
        if not isfinite(args.bpm) or args.bpm <= 0:
            raise ValueError("Tempo must be positive and finite")
        direction = PercussionDirection(args.volume, args.solo)
        soundfont = resolve_soundfont(args.soundfont)
    except (ValueError, FileNotFoundError) as exc:
        parser.error(str(exc))

    conductor = Conductor()
    composition, soloist = build_take2(
        conductor, create_take2_players(soundfont), args.bpm, direction, seed=args.seed
    )
    output = conductor.write_wav(composition, args.output)
    print(f"Wrote {output} (double-time solo by {soloist})")


if __name__ == "__main__":
    main()
