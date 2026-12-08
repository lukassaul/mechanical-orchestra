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
from .instrumentalists.midi_players import MelodyPlayer, Organist
from .instrumentalists.percussion import PercussionDirection
from .instruments.fluidsynth import MidiInstrumentFactory
from .musical_material import MidiEvent, Note, Piece
from .musicxml import LeadSheet, load_lead_sheet
from .take2 import create_take2_players
from .take3 import create_melody_players


DEFAULT_SCORE = Path("scores/giant_steps_draft.musicxml")
INTRO_BARS = 4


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
    notes: tuple[Note, ...], ambient: AmbientSound, intro_beats: int, solo: int, rng: Random,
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
            chord = ambient.chord_at(intro_beats + note.start_beat)
            chord_tones = {pitch % 12 for pitch in chord}
            candidates = [note.pitch + step * size for size in (1, 2)
                          if 0 <= note.pitch + step * size <= 127]
            pitch = next((value for value in candidates if value % 12 in chord_tones),
                         candidates[-1] if candidates else note.pitch)
            note = replace(note, pitch=pitch)
        interpreted.append(note)
    return (*interpreted, notes[-1])


def build_take4(
    conductor: Conductor, score: LeadSheet, soundfont: Path, direction: PercussionDirection,
    *, seed: int,
) -> Composition:
    piece = replace(score.piece, bars=score.piece.bars + INTRO_BARS)
    intro_beats = INTRO_BARS * piece.beats_per_bar
    harmony = tuple(
        replace(chord, start_bar=chord.start_bar + INTRO_BARS,
                start_beat=None if chord.start_beat is None else chord.start_beat + intro_beats)
        for chord in score.chords
    )
    ambient = AmbientSound(score.chords[0].pitches[0] % 12, chords=harmony)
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
    sax = replace(organ, name="tenor-sax1", gain=2.2,
                  instrument=MidiInstrumentFactory(soundfont).create("melody"))

    phrasing = _interpret_melody(
        score.melody, ambient, intro_beats, direction.solo, Random(f"{seed}:tenor-sax1:phrasing")
    )
    written = _written_part(sax.name, MelodyPlayer(sax.instrument, phrasing).events(score.piece),
                            score.piece)
    written.update(_written_part(organ.name, Organist(organ.instrument, score.chords).events(score.piece),
                                 score.piece))
    written = {(bar + INTRO_BARS, player): events for (bar, player), events in written.items()}
    dynamics = Dynamics(
        bar_offsets=(-14, -9, -5, 0) + tuple((6, -4, 0, 4)[bar % 4] for bar in range(score.piece.bars)),
    )
    return conductor.conduct_percussion(
        piece, [*rhythm, *melody, organ, sax], direction, seed=seed, closing=False,
        ambient=ambient, written_measures=written, dynamics=dynamics,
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
    print(f"Wrote {output} ({INTRO_BARS}-bar intro, {score.piece.bars} score bars at {score.piece.bpm:g} BPM)")


if __name__ == "__main__":
    main()
