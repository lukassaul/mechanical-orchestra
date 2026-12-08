"""Play the Take2 rhythm section with seven melody players."""

from math import isfinite
from pathlib import Path

from .ambient_sound import AmbientSound
from .core import Conductor
from .ensemble2 import resolve_soundfont
from .instrumentalists.melody_riffs import MelodyRiffPlayer
from .instrumentalists.percussion import PercussionDirection
from .instruments.fluidsynth import FluidSynthInstrument
from .take2 import arrangement_parser, build_take2, create_take2_players


TONICS = {
    "C": 0, "C#": 1, "DB": 1, "D": 2, "D#": 3, "EB": 3, "E": 4,
    "F": 5, "F#": 6, "GB": 6, "G": 7, "G#": 8, "AB": 8,
    "A": 9, "A#": 10, "BB": 10, "B": 11,
}


def create_melody_players(soundfont: Path, tonic: int) -> tuple[MelodyRiffPlayer, ...]:
    return (
        MelodyRiffPlayer(
            "marimba1", FluidSynthInstrument(soundfont, program=12), (60 + tonic,), (0, 4, 8, 12),
            repeat_bars=16, initial_bars=16, velocity=93, double_chance=0.16,
            miss_chance=0.08, offbeat_chance=0.40, gain=0.68,
            pitch_weights=(75, 10, 10, 5), preferred_rhythms=("hi-hat1", "shaker1"),
        ),
        MelodyRiffPlayer(
            "pizzicato1", FluidSynthInstrument(soundfont, program=45), (48 + tonic,), (0, 12, 20),
            repeat_bars=8, initial_bars=6, velocity=90, double_chance=0.10,
            miss_chance=0.12, offbeat_chance=0.43, gain=0.60, pulses_per_bar=6,
            pitch_weights=(70, 15, 10, 5), preferred_rhythms=("conga1", "woodblock1"),
        ),
        MelodyRiffPlayer(
            "muted-trumpet1", FluidSynthInstrument(soundfont, program=59), (60 + tonic,), (6,),
            repeat_bars=4, initial_bars=3, velocity=84, double_chance=0.18,
            miss_chance=0.12, offbeat_chance=0.45, gain=0.57,
            pitch_weights=(55, 10, 10, 25),
            preferred_rhythms=("vibraslap1", "claves1", "agogo1", "cowbell1"),
        ),
        MelodyRiffPlayer(
            "electric-piano1", FluidSynthInstrument(soundfont, program=4), (60 + tonic,), (4, 12),
            repeat_bars=8, initial_bars=8, velocity=92, double_chance=0.22,
            miss_chance=0.10, offbeat_chance=0.38, gain=0.64,
            pitch_weights=(65, 10, 15, 10), preferred_rhythms=("snare1", "low-tom1", "mid-tom1"),
        ),
        MelodyRiffPlayer(
            "piccolo1", FluidSynthInstrument(soundfont, program=72), (84 + tonic,), (2, 10),
            repeat_bars=4, initial_bars=2, velocity=77, double_chance=0.20,
            miss_chance=0.11, offbeat_chance=0.46, gain=0.38,
            pitch_weights=(55, 10, 20, 15), preferred_rhythms=("shaker1", "triangle1"),
            sustain_weights=(75, 20, 5),
        ),
        MelodyRiffPlayer(
            "organ1", FluidSynthInstrument(soundfont, program=19, effect="leslie"),
            (48 + tonic,), (0, 8), repeat_bars=8, initial_bars=5,
            velocity=77, double_chance=0.11, miss_chance=0.04, offbeat_chance=0.20, gain=0.48,
            pitch_weights=(80, 5, 5, 10), preferred_rhythms=("kick1", "low-tom1"),
            sustain_weights=(35, 40, 25),
        ),
        MelodyRiffPlayer(
            "violin1", FluidSynthInstrument(soundfont, program=40), (72 + tonic,), (0, 8, 16),
            repeat_bars=6, initial_bars=4, velocity=82, double_chance=0.14,
            miss_chance=0.08, offbeat_chance=0.32, gain=0.52, pulses_per_bar=6,
            pitch_weights=(60, 10, 15, 15), preferred_rhythms=("conga1", "woodblock1"),
            sustain_weights=(50, 30, 20),
        ),
    )


def main() -> None:
    parser = arrangement_parser(__doc__, "take3.wav")
    parser.add_argument("--key", default="E", help="Opening major key (default: E)")
    args = parser.parse_args()
    key = args.key.upper().replace("♯", "#").replace("♭", "B")
    try:
        if key not in TONICS:
            raise ValueError(f"Unknown key: {args.key}. Use a major tonic such as E, Bb, or F#.")
        if not isfinite(args.bpm) or args.bpm <= 0:
            raise ValueError("Tempo must be positive and finite")
        direction = PercussionDirection(args.volume, args.solo)
        soundfont = resolve_soundfont(args.soundfont)
    except (ValueError, FileNotFoundError) as exc:
        parser.error(str(exc))

    tonic = TONICS[key]
    players = create_take2_players(soundfont) + create_melody_players(soundfont, tonic)
    conductor = Conductor()
    composition, soloist = build_take2(
        conductor, players, args.bpm, direction, seed=args.seed,
        return_interval=2, ambient=AmbientSound(tonic),
    )
    output = conductor.write_wav(composition, args.output)
    print(f"Wrote {output} (double-time solo by {soloist})")


if __name__ == "__main__":
    main()
