"""Small, audio-first contracts and a deterministic multitrack conductor."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path
from random import Random
from typing import Mapping, Protocol, Sequence

import numpy as np
import soundfile as sf

from .ambient_sound import AmbientSound
from .instrumentalists.percussion import PercussionDirection, Percussionist, PercussionTake
from .musical_material import MidiEvent, Piece


@dataclass(frozen=True)
class AudioClip:
    """Audio samples with a position in seconds on the shared timeline."""

    samples: np.ndarray
    start_seconds: float
    sample_rate: int

    def __post_init__(self) -> None:
        if self.start_seconds < 0:
            raise ValueError("start_seconds must be nonnegative")
        if self.sample_rate <= 0:
            raise ValueError("sample_rate must be positive")
        if self.samples.ndim not in (1, 2):
            raise ValueError("samples must be mono or multichannel")


@dataclass(frozen=True)
class PerformanceDirection:
    """A minimal instruction; future versions may carry MusicXML, MIDI, or other material."""

    start_seconds: float
    duration_seconds: float
    instruction: str

    def __post_init__(self) -> None:
        if self.start_seconds < 0 or self.duration_seconds < 0:
            raise ValueError("direction times must be nonnegative")


class Instrument(Protocol):
    def render(self, direction: PerformanceDirection, sample_rate: int) -> np.ndarray:
        """Return mono or multichannel audio; a tail may exceed direction duration."""
        ...


class Instrumentalist(Protocol):
    def perform(self, direction: PerformanceDirection, sample_rate: int) -> np.ndarray:
        """Interpret a direction, operate an instrument, and return audio."""
        ...


class InstrumentFactory(Protocol):
    def create(self, name: str) -> Instrument: ...


class InstrumentalistFactory(Protocol):
    def create(self, name: str, instrument: Instrument) -> Instrumentalist: ...


@dataclass
class Track:
    name: str
    instrumentalist: Instrumentalist
    directions: list[PerformanceDirection] = field(default_factory=list)
    gain: float = 1.0
    mute: bool = False


@dataclass
class Composition:
    """A Composer can construct this using resources from its factories."""

    tracks: list[Track] = field(default_factory=list)


@dataclass(frozen=True)
class Dynamics:
    """Conductor's velocity offsets by bar, with variation around each target."""

    bar_offsets: tuple[int, ...] = ()
    spread: int = 18

    def __post_init__(self) -> None:
        if not 1 <= self.spread <= 126:
            raise ValueError("Velocity spread must be between 1 and 126")

    def choose(self, velocity: int, bar: int, previous: int | None, rng: Random) -> int:
        offset = self.bar_offsets[bar] if bar < len(self.bar_offsets) else 0
        center = min(127, max(1, velocity + offset))
        choices = [
            value for value in range(max(1, center - self.spread), min(127, center + self.spread) + 1)
            if value != previous
        ]
        weights = [self.spread + 1 - abs(value - center) for value in choices]
        return rng.choices(choices, weights=weights)[0]


class Conductor:
    """Sequentially generate tracks, then assemble audio on one timeline."""

    def __init__(self, sample_rate: int = 44100) -> None:
        if sample_rate <= 0:
            raise ValueError("sample_rate must be positive")
        self.sample_rate = sample_rate

    def conduct_percussion(
        self,
        piece: Piece,
        players: Sequence[Percussionist],
        direction: PercussionDirection,
        *,
        seed: int,
        closing: bool = True,
        unison_opening: bool = False,
        ambient: AmbientSound | None = None,
        written_measures: Mapping[tuple[int, str], tuple[MidiEvent, ...]] | None = None,
        dynamics: Dynamics | None = None,
    ) -> Composition:
        """Schedule phrases and exact written measures, with optional shared musical history."""
        names = {player.name for player in players}
        if not players or len(names) != len(players):
            raise ValueError("Percussionists must have distinct names")
        if piece.beats_per_bar != 4:
            raise ValueError("The percussion timeline requires four reference beats per bar")
        score: dict[int, dict[str, tuple[MidiEvent, ...]]] = {}
        for (bar, name), events in (written_measures or {}).items():
            if not 0 <= bar < piece.bars or name not in names:
                raise ValueError("Written measure must name an existing bar and player")
            if any(not 0 <= event.beat <= piece.beats_per_bar
                   or (event.on and event.beat == piece.beats_per_bar) for event in events):
                raise ValueError("Written MIDI events must fit inside their measure")
            score.setdefault(bar, {})[name] = events

        independent = [player for player in players if player.unison_with is None]
        followers = {
            player.name: player.unison_with for player in players if player.unison_with is not None
        }
        if set(followers.values()) - {player.name for player in independent}:
            raise ValueError("Unison players must follow an independent percussionist")

        rngs = {player.name: Random(f"{seed}:{player.name}") for player in independent}
        entrances = {
            player.name: round((piece.bars - 1) * player.entrance) for player in independent
        }
        repeats = {player.name: player.repeat_length(direction) for player in independent}
        next_change = {
            player.name: entrances[player.name] + player.first_change(repeats[player.name])
            for player in independent
        }
        previous: dict[str, tuple[MidiEvent, ...]] = {}
        patterns: dict[str, tuple[MidiEvent, ...]] = {}
        takes: dict[str, list[MidiEvent]] = {name: [] for name in names}
        last_accent: dict[str, int] = {}
        releases: dict[str, MidiEvent] = {}
        velocity_rngs = {name: Random(f"{seed}:{name}:velocity") for name in names} if dynamics else {}
        velocities: dict[str, int] = {}

        def record_bar(bar: int, measures: dict[str, tuple[MidiEvent, ...]]) -> None:
            bar_start = bar * piece.beats_per_bar
            for name, measure in measures.items():
                played = []
                for event in measure:
                    if dynamics is not None and event.on:
                        velocity = dynamics.choose(
                            event.velocity, bar, velocities.get(name), velocity_rngs[name]
                        )
                        velocities[name] = velocity
                        event = replace(event, velocity=velocity)
                    played.append(event)
                    takes[name].append(replace(event, beat=bar_start + event.beat))
                measures[name] = tuple(played)
            if ambient is not None:
                ambient.hear(measures)

        for bar in range(piece.bars):
            bar_start = bar * piece.beats_per_bar
            written = score.get(bar, {})
            current = dict(written)
            for player in independent:
                name = player.name
                if bar < entrances[name]:
                    continue
                entering = bar == entrances[name]
                if entering or bar == next_change[name]:
                    peers = {
                        other: previous[other] for other in sorted(previous)
                        if other != name and followers.get(other) != name
                    }
                    is_accent = player.bar_chance is not None
                    require_hit = is_accent and (
                        bar == piece.bars - 1 or bar - last_accent.get(name, bar) > 3
                    )
                    measure = player.choose_measure(
                        direction, peers, rngs[name], entering=entering, require_hit=require_hit,
                        ambient=ambient,
                    )
                    patterns[name] = measure
                    if not entering:
                        next_change[name] += repeats[name]
                if name not in written:
                    measure = patterns[name]
                    if ambient is not None and ambient.chords:
                        measure = player.voice_measure(measure, ambient, bar_start)
                    current[name] = measure
                if player.bar_chance is not None and current[name]:
                    last_accent[name] = bar

            for player in players:
                leader = followers.get(player.name)
                if leader is not None and leader in current and player.name not in written:
                    current[player.name] = player.follow_measure(current[leader])

            for name, measure in current.items():
                carried = releases.pop(name, None)
                if carried is not None:
                    # A written cue can interrupt a held note before its scheduled release.
                    current[name] = (replace(carried, beat=0),) + measure if name in written else (carried,)
                elif measure and measure[-1].beat > piece.beats_per_bar:
                    release = measure[-1]
                    if bar + 1 < piece.bars:
                        releases[name] = replace(release, beat=release.beat - piece.beats_per_bar)
                        current[name] = measure[:-1]
                    else:
                        current[name] = measure[:-1] + (replace(release, beat=piece.beats_per_bar),)

            previous = current.copy()
            if unison_opening and bar == 0:
                for player in players:
                    measure = current.get(player.name)
                    if (measure is not None and player.name not in written
                            and not any(event.on and event.beat == 0 for event in measure)):
                        current[player.name] = player.closing_hit(0) + measure
            record_bar(bar, current)

        if closing:
            for bar, hit_count in ((piece.bars, 4), (piece.bars + 1, 1)):
                ending = {
                    player.name: tuple(
                        event for beat in range(hit_count) for event in player.closing_hit(beat)
                    )
                    for player in players
                }
                record_bar(bar, ending)

        # Leave space for the last sound to decay.
        recording = replace(piece, bars=piece.bars + 2) if closing else piece
        duration = recording.total_beats * 60 / recording.bpm
        whole_take = PerformanceDirection(0, duration, "Percussion ensemble")
        tracks = []
        for player in players:
            tracks.append(Track(
                player.name,
                PercussionTake(player, tuple(takes[player.name]), recording),
                [whole_take],
                gain=direction.volume * player.gain,
            ))
        return Composition(tracks)

    def perform(self, composition: Composition) -> np.ndarray:
        positioned: list[tuple[np.ndarray, int]] = []
        total_samples = 0
        channels = 1

        for track in composition.tracks:
            if track.mute:
                continue
            for direction in track.directions:
                audio = np.asarray(
                    track.instrumentalist.perform(direction, self.sample_rate),
                    dtype=np.float64,
                )
                if audio.ndim not in (1, 2):
                    raise ValueError("performer audio must be mono or multichannel")
                if not np.all(np.isfinite(audio)):
                    raise ValueError("performer audio must contain finite samples")
                if audio.ndim == 2 and audio.shape[1] not in (1, 2):
                    raise ValueError("only mono and stereo audio are supported")
                channels = max(channels, 1 if audio.ndim == 1 else audio.shape[1])
                offset = round(direction.start_seconds * self.sample_rate)
                positioned.append((audio * track.gain, offset))
                total_samples = max(total_samples, offset + len(audio))

        mix = np.zeros((total_samples, channels), dtype=np.float64)
        for audio, offset in positioned:
            if audio.ndim == 1:
                audio = audio[:, None]
            if audio.shape[1] == 1 and channels == 2:
                audio = np.repeat(audio, 2, axis=1)
            mix[offset : offset + len(audio)] += audio
        return mix

    def write_wav(self, composition: Composition, path: str | Path) -> Path:
        audio = self.perform(composition)
        peak = float(np.max(np.abs(audio))) if audio.size else 0.0
        if peak > 1.0:
            audio = audio / peak
        output = Path(path)
        sf.write(output, audio, self.sample_rate)
        return output
