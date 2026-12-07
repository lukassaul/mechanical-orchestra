"""Conduct six improvising percussionists and write their performance to WAV."""

from __future__ import annotations

import argparse
from math import isfinite
from pathlib import Path

from .core import Conductor
from .instrumentalists.percussion import PercussionDirection, Percussionist
from .instruments.fluidsynth import MidiInstrumentFactory
from .musical_material import Piece


PROJECT_SOUNDFONT = Path("assets/soundfonts/GeneralUser-GS.sf2")
SYSTEM_SOUNDFONT = Path("/usr/share/sounds/sf2/TimGM6mb.sf2")


def create_percussionists(soundfont: Path) -> tuple[Percussionist, ...]:
    factory = MidiInstrumentFactory(soundfont)
    return (
        Percussionist(
            "hi-hat1", factory.create("drums"), (42,), (0, 4, 8, 12),
            repeat_bars=16, initial_bars=16, velocity=88,
            double_chance=1 / 8, miss_chance=1 / 8, offbeat_chance=0.48,
        ),
        Percussionist(
            "kick1", factory.create("drums"), (36,), (0, 8),
            repeat_bars=12, initial_bars=8, velocity=114,
            double_chance=0.16, miss_chance=0.06, offbeat_chance=0.27,
            offset=-1, accent_ratio=0.78,
        ),
        Percussionist(
            "snare1", factory.create("drums"), (38,), (4, 12),
            repeat_bars=16, initial_bars=12, velocity=112,
            double_chance=0.21, miss_chance=0.05, offbeat_chance=0.37,
            accent_ratio=0.48,
        ),
        Percussionist(
            "shaker1", factory.create("drums"), (82,), (0, 4, 8, 12),
            repeat_bars=10, initial_bars=4, velocity=84,
            double_chance=0.29, miss_chance=0.06, offbeat_chance=0.58, offset=2,
        ),
        Percussionist(
            "conga1", factory.create("drums"), (64, 63), (4, 12),
            repeat_bars=12, initial_bars=10, velocity=97,
            double_chance=0.24, miss_chance=0.10, offbeat_chance=0.50,
            offset=-1, accent_ratio=0.8,
        ),
        Percussionist(
            "woodblock1", factory.create("drums"), (76,), (12,),
            repeat_bars=16, initial_bars=14, velocity=88,
            double_chance=0.27, miss_chance=0.14, offbeat_chance=0.64,
            offset=-1, gain=0.8,
        ),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bars", type=int, default=32, help="Improvised bars before the ending")
    parser.add_argument("--bpm", type=float, default=120)
    parser.add_argument("--seed", type=int, default=0, help="Seed for repeatable improvisation")
    parser.add_argument("--solo", type=int, default=5, choices=range(1, 11),
                        help="1 plays straight; 10 favors offbeats and frequent changes")
    parser.add_argument("--volume", type=float, default=0.75, help="Mix level from 0 to 1")
    parser.add_argument("--repeat-bars", type=int, help="Override the repeat length for all players")
    parser.add_argument("--soundfont", type=Path, help="Path to a General MIDI SoundFont")
    parser.add_argument("--output", type=Path, default=Path("ensemble2.wav"))
    args = parser.parse_args()

    try:
        if not isfinite(args.bpm):
            raise ValueError("Tempo must be finite")
        piece = Piece(bars=args.bars, bpm=args.bpm)
        direction = PercussionDirection(args.volume, args.solo, args.repeat_bars)
    except ValueError as exc:
        parser.error(str(exc))

    soundfont = args.soundfont or PROJECT_SOUNDFONT
    if args.soundfont is None and not soundfont.is_file() and SYSTEM_SOUNDFONT.is_file():
        soundfont = SYSTEM_SOUNDFONT
    if not soundfont.is_file():
        parser.error(f"SoundFont missing: {soundfont}. Run python scripts/install_soundfonts.py "
                     "or give a SoundFont path with --soundfont.")

    conductor = Conductor()
    composition = conductor.conduct_percussion(
        piece, create_percussionists(soundfont), direction, seed=args.seed
    )
    output = conductor.write_wav(composition, args.output)
    print(f"Wrote {output} ({piece.bars} bars at {piece.bpm:g} BPM and a five-hit ending)")


if __name__ == "__main__":
    main()
