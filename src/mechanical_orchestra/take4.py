"""Play the 16-bar Giant Steps draft with the Take3 ensemble."""

import argparse
from dataclasses import replace
from math import isfinite
from pathlib import Path
from typing import Sequence

from .ambient_sound import AmbientSound
from .core import Composition, Conductor
from .ensemble2 import resolve_soundfont
from .instrumentalists.midi_players import MelodyPlayer, Organist
from .instrumentalists.percussion import PercussionDirection
from .instruments.fluidsynth import MidiInstrumentFactory
from .musical_material import MidiEvent, Piece
from .musicxml import LeadSheet, load_lead_sheet
from .take2 import create_take2_players
from .take3 import create_melody_players


DEFAULT_SCORE = Path("scores/giant_steps_draft.musicxml")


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


def build_take4(
    conductor: Conductor, score: LeadSheet, soundfont: Path, direction: PercussionDirection,
    *, seed: int,
) -> Composition:
    ambient = AmbientSound(score.chords[0].pitches[0] % 12, chords=score.chords)
    rhythm = [replace(player, gain=player.gain * 0.8) for player in create_take2_players(soundfont)]
    accompaniment = create_melody_players(soundfont, ambient.tonic)
    organ = next(player for player in accompaniment if player.name == "organ1")
    melody = [
        replace(player, gain=player.gain * 0.8)
        for player in accompaniment if player.name != organ.name
    ]
    organ = replace(organ, gain=organ.gain * 2)
    sax = replace(organ, name="tenor-sax1", gain=2.2,
                  instrument=MidiInstrumentFactory(soundfont).create("melody"))

    written = _written_part(sax.name, MelodyPlayer(sax.instrument, score.melody).events(score.piece),
                            score.piece)
    written.update(_written_part(organ.name, Organist(organ.instrument, score.chords).events(score.piece),
                                 score.piece))
    return conductor.conduct_percussion(
        score.piece, [*rhythm, *melody, organ, sax], direction, seed=seed, closing=False,
        ambient=ambient, written_measures=written,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--score", type=Path, default=DEFAULT_SCORE)
    parser.add_argument("--bpm", type=float, help="Override the score tempo")
    parser.add_argument("--seed", type=int, default=0, help="Seed for the accompaniment")
    parser.add_argument("--solo", type=int, default=5, choices=range(1, 11),
                        help="Straight-to-solo setting for the accompaniment")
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
    print(f"Wrote {output} ({score.piece.bars} bars at {score.piece.bpm:g} BPM)")


if __name__ == "__main__":
    main()
