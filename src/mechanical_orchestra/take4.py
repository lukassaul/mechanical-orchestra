"""Play the 16-bar Giant Steps draft with the Take3 ensemble."""

import argparse
from dataclasses import replace
from math import isfinite
from pathlib import Path
from random import Random
from typing import Sequence

from .ambient_sound import AmbientSound
from .core import Composition, Conductor, Dynamics
from .ensemble2 import resolve_soundfont
from .instrumentalists.jazz import piano_comp, sax_double_time
from .instrumentalists.midi_players import MelodyPlayer, Organist
from .instrumentalists.percussion import PercussionDirection, Percussionist
from .instruments.fluidsynth import FluidSynthInstrument, MidiInstrumentFactory
from .musical_material import ChordChange, MidiEvent, Note, Piece
from .musicxml import LeadSheet, load_lead_sheet
from .take2 import create_take2_players
from .take3 import create_melody_players


DEFAULT_SCORE = Path("scores/giant_steps_draft.musicxml")
INTRO_BARS = 4
BREAK_HITS = ((0, 1.5, 3), (0, 2.5), (1, 3), (0, 1, 2.5))


def _written_part(
    name: str, events: Sequence[MidiEvent], piece: Piece
) -> dict[tuple[int, str], tuple[MidiEvent, ...]]:
    measures: list[list[MidiEvent]] = [[] for _ in range(piece.bars)]
    for event in events:
        bar, beat = divmod(event.beat, piece.beats_per_bar)
        if not event.on and beat == 0 and bar > 0:
            bar, beat = bar - 1, piece.beats_per_bar
        measures[int(bar)].append(replace(event, beat=beat))
    return {
        (bar, name): tuple(sorted(measure, key=lambda event: (event.beat, event.on)))
        for bar, measure in enumerate(measures)
    }


def _interpret_melody(
    notes: tuple[Note, ...], ambient: AmbientSound, start_beat: int, solo: int, rng: Random,
) -> tuple[Note, ...]:
    if solo == 1 or len(notes) < 3:
        return notes

    interpreted = [notes[0]]
    for note in notes[1:-1]:
        freedom = (solo - 1) / 9
        if note.start_beat % 4 == 0:
            freedom *= 0.6
        roll = rng.random()
        if roll < 0.26 * freedom:
            continue
        if roll < 0.88 * freedom:
            step = -1 if roll < 0.57 * freedom else 1
            chord = ambient.chord_at(start_beat + note.start_beat)
            chord_tones = {pitch % 12 for pitch in chord}
            candidates = [note.pitch + step * size for size in (1, 2)
                          if 0 <= note.pitch + step * size <= 127]
            pitch = next((value for value in candidates if value % 12 in chord_tones),
                         candidates[-1] if candidates else note.pitch)
            note = replace(note, pitch=pitch)
        interpreted.append(note)
    return (*interpreted, notes[-1])


def _place_chords(chords: tuple[ChordChange, ...], start_bar: int) -> tuple[ChordChange, ...]:
    return tuple(
        replace(chord, start_bar=chord.start_bar + start_bar,
                start_beat=None if chord.start_beat is None else chord.start_beat + start_bar * 4)
        for chord in chords
    )


def _walking_bass(
    ambient: AmbientSound, beats: range, home: int, velocity: int,
) -> tuple[Note, ...]:
    notes = []
    pitch = home
    for beat in beats:
        pulse = beat % 4
        chord = ambient.chord_at(beat)
        upcoming = ambient.chord_at(beat + 1)
        if pulse == 0 or chord != ambient.chord_at(beat - 1):
            target = chord[0]
        elif upcoming and upcoming != chord:
            target = upcoming[0] - 1
        else:
            target = chord[pulse % len(chord)]
        pitch = min((note for note in range(28, 49) if note % 12 == target % 12),
                    key=lambda note: abs(note - pitch))
        notes.append(Note(pitch, beat, 1, velocity))
    return tuple(notes)


def _breakdown_hits(player: Percussionist, hits: tuple[float, ...]) -> tuple[MidiEvent, ...]:
    events = []
    for beat in hits:
        on, off = player.closing_hit(beat)
        if not player.instrument.drums:
            off = replace(off, beat=beat + 0.3)
        events.extend((on, off))
    return tuple(events)


def build_take4(
    conductor: Conductor, score: LeadSheet, soundfont: Path, direction: PercussionDirection,
    *, seed: int,
) -> Composition:
    break_bar = INTRO_BARS + score.piece.bars
    solo_bar = break_bar + len(BREAK_HITS)
    second_break = solo_bar + score.piece.bars
    return_bar = second_break + len(BREAK_HITS)
    piece = replace(score.piece, bars=return_bar + score.piece.bars)
    opening = score.chords[:1]
    harmony = (
        *opening, *_place_chords(score.chords, INTRO_BARS), *_place_chords(opening, break_bar),
        *_place_chords(score.chords, solo_bar), *_place_chords(opening, second_break),
        *_place_chords(score.chords, return_bar), *_place_chords(opening, piece.bars),
    )
    ambient = AmbientSound(opening[0].pitches[0] % 12, chords=harmony)
    rhythm = [replace(player, gain=player.gain * 0.8) for player in create_take2_players(soundfont)]
    entrance = INTRO_BARS / (piece.bars - 1)
    accompaniment = [
        replace(player, entrance=entrance) for player in create_melody_players(soundfont, ambient.tonic)
    ]
    organ = next(player for player in accompaniment if player.name == "organ1")
    melody = [
        replace(player, gain=player.gain * 0.8)
        for player in accompaniment if player.name != organ.name
    ]
    organ = replace(organ, gain=organ.gain * 2)
    sax = replace(organ, name="tenor-sax1", pitches=(60 + ambient.tonic,), gain=2.2,
                  instrument=MidiInstrumentFactory(soundfont).create("melody"))
    bass = Percussionist(
        "walking-bass1", FluidSynthInstrument(soundfont, program=32),
        (24 + ambient.tonic,), (0, 4, 8, 12), repeat_bars=1, initial_bars=1,
        velocity=92, double_chance=0, miss_chance=0, offbeat_chance=0, gain=1.6,
    )
    piano = replace(
        bass, name="grand-piano1", instrument=FluidSynthInstrument(soundfont, program=0),
        pitches=(48 + ambient.tonic,), velocity=82, gain=1.35, entrance=entrance,
    )
    players = [*rhythm, bass, *melody, organ, piano, sax]

    bass_notes = tuple(
        note
        for beats in (
            range(0, break_bar * 4), range(solo_bar * 4, second_break * 4),
            range(return_bar * 4, piece.total_beats),
        )
        for note in _walking_bass(ambient, beats, bass.pitches[0], bass.velocity)
    )
    written = _written_part(bass.name, MelodyPlayer(bass.instrument, bass_notes).events(piece), piece)
    organ_score = _written_part(
        organ.name, Organist(organ.instrument, score.chords).events(score.piece), score.piece
    )
    for chorus, start_bar in enumerate((INTRO_BARS, return_bar)):
        seed_label = f"{seed}:tenor-sax1:phrasing"
        rng = Random(f"{seed_label}:return" if chorus else seed_label)
        phrasing = _interpret_melody(score.melody, ambient, start_bar * 4, direction.solo, rng)
        sax_score = _written_part(
            sax.name, MelodyPlayer(sax.instrument, phrasing).events(score.piece), score.piece
        )
        written.update({(start_bar + bar, player): events
                        for (bar, player), events in (organ_score | sax_score).items()})
    sax_solo = sax_double_time(
        ambient, solo_bar, score.piece.bars, Random(f"{seed}:tenor-sax1:double-time")
    )
    solo_score = _written_part(
        sax.name, MelodyPlayer(sax.instrument, sax_solo).events(piece), piece
    )
    for bar in range(solo_bar, second_break):
        written[bar, sax.name] = solo_score[bar, sax.name]
        for player in (*melody, organ):
            written[bar, player.name] = ()

    piano_rng = Random(f"{seed}:grand-piano1:comp")
    piano_notes = tuple(
        note for start in (INTRO_BARS, solo_bar, return_bar)
        for note in piano_comp(ambient, start, score.piece.bars, piano_rng)
    )
    written.update(_written_part(
        piano.name, MelodyPlayer(piano.instrument, piano_notes).events(piece), piece
    ))
    for breakdown in (break_bar, second_break):
        for offset, hits in enumerate(BREAK_HITS):
            for player in players:
                written[breakdown + offset, player.name] = _breakdown_hits(player, hits)

    chorus_dynamics = tuple((6, -4, 0, 4)[bar % 4] for bar in range(score.piece.bars))
    dynamics = Dynamics(
        bar_offsets=(
            (-14, -9, -5, 0) + chorus_dynamics + (-2, -6, 2, 8)
            + chorus_dynamics + (0, 3, 5, 8) + chorus_dynamics + (8, 12)
        ),
    )
    return conductor.conduct_percussion(
        piece, players, direction, seed=seed, ambient=ambient,
        written_measures=written, dynamics=dynamics,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score", type=Path, default=DEFAULT_SCORE)
    parser.add_argument("--bpm", type=float, help="Override the score tempo")
    parser.add_argument("--seed", type=int, default=0, help="Seed for phrasing, dynamics, and rhythm")
    parser.add_argument("--solo", type=int, default=5, choices=range(1, 11),
                        help="Straight-to-solo setting for the melody and accompaniment")
    parser.add_argument("--volume", type=float, default=0.75, help="Mix level from 0 to 1")
    parser.add_argument("--soundfont", type=Path, help="Path to a General MIDI SoundFont")
    parser.add_argument("--output", type=Path, default=Path("take4.wav"))
    args = parser.parse_args()
    try:
        if args.bpm is not None and (not isfinite(args.bpm) or args.bpm <= 0):
            raise ValueError("Tempo must be positive and finite")
        score = load_lead_sheet(args.score, bpm=args.bpm)
        direction = PercussionDirection(args.volume, args.solo)
        soundfont = resolve_soundfont(args.soundfont)
        conductor = Conductor()
        composition = build_take4(conductor, score, soundfont, direction, seed=args.seed)
    except (ValueError, FileNotFoundError) as exc:
        parser.error(str(exc))

    output = conductor.write_wav(composition, args.output)
    print(f"Wrote {output} (head, {score.piece.bars}-bar tenor solo, and head out at {score.piece.bpm:g} BPM)")


if __name__ == "__main__":
    main()
