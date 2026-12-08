"""One-measure percussion improvisation with four subdivisions per pulse."""

from __future__ import annotations

from dataclasses import dataclass, replace
from random import Random
from typing import TYPE_CHECKING, Mapping

from ..musical_material import MidiEvent, Piece

if TYPE_CHECKING:
    import numpy as np

    from ..ambient_sound import AmbientSound
    from ..core import PerformanceDirection
    from ..instruments.fluidsynth import FluidSynthInstrument


@dataclass(frozen=True)
class PercussionDirection:
    volume: float = 0.75
    solo: int = 5
    repeat_bars: int | None = None
    hold_notes: bool = True

    def __post_init__(self) -> None:
        if not 0 <= self.volume <= 1:
            raise ValueError("Volume must be between 0 and 1")
        if not 1 <= self.solo <= 10:
            raise ValueError("Straight-to-solo setting must be between 1 and 10")
        if self.repeat_bars is not None and self.repeat_bars < 1:
            raise ValueError("Repeat length must be at least one bar")


@dataclass(frozen=True)
class Percussionist:
    name: str
    instrument: FluidSynthInstrument
    pitches: tuple[int, ...]
    anchors: tuple[int, ...]
    repeat_bars: int
    initial_bars: int
    velocity: int
    double_chance: float
    miss_chance: float
    offbeat_chance: float
    offset: int = 1
    accent_ratio: float = 0.65
    gain: float = 1.0
    entrance: float = 0.0
    bar_chance: float | None = None
    unison_with: str | None = None
    pulses_per_bar: int = 4

    def repeat_length(self, direction: PercussionDirection) -> int:
        if self.bar_chance is not None:
            return 1
        if direction.repeat_bars is not None:
            return direction.repeat_bars
        if direction.solo < 5:
            return self.repeat_bars + (5 - direction.solo) * 2
        progress = (direction.solo - 5) / 5
        return round(self.repeat_bars * (1 - progress) + 2 * progress)

    def first_change(self, repeat_length: int) -> int:
        return max(1, round(self.initial_bars * repeat_length / self.repeat_bars))

    def choose_measure(
        self,
        direction: PercussionDirection,
        previous: Mapping[str, tuple[MidiEvent, ...]],
        rng: Random,
        *,
        entering: bool = False,
        require_hit: bool = False,
        ambient: AmbientSound | None = None,
    ) -> tuple[MidiEvent, ...]:
        steps_per_bar = self.pulses_per_bar * 4
        if self.bar_chance is not None:
            if not (entering or require_hit) and rng.random() >= self.bar_chance:
                return ()
            step = rng.choice(self.anchors)
            if direction.solo > 1 and rng.random() < (direction.solo - 1) / 9:
                step = min(steps_per_bar - 1, max(0, step + self.offset))
            return self._measure({step: self.velocity})

        if direction.solo == 1:
            return self._measure({step: self.anchor_velocity(step) for step in self.anchors})

        candidates = [measure for measure in previous.values() if measure]
        if ambient is not None:
            candidates = [measure for _, measure in ambient.rhythms(self.name)]
        if not entering and candidates and rng.random() < 0.08:
            return self.borrow_measure(rng.choice(candidates))

        activity = (direction.solo - 1) / 4
        offbeat_activity = max(0, (direction.solo - 5) / 5)
        hits: dict[int, int] = {}
        for anchor in self.anchors:
            roll = rng.random()
            if roll < self.miss_chance * activity:
                continue
            velocity = self.anchor_velocity(anchor)
            if offbeat_activity and rng.random() < self.offbeat_chance * offbeat_activity:
                anchor = min(steps_per_bar - 1, max(0, anchor + self.offset))
            hits[anchor] = velocity
            if roll < (self.miss_chance + self.double_chance) * activity:
                if 0 <= anchor + self.offset < steps_per_bar:
                    hits.setdefault(anchor + self.offset, round(velocity * self.accent_ratio))
        if not hits:
            step = self.anchors[0]
            hits[step] = self.anchor_velocity(step)
        return self._measure(hits)

    def borrow_measure(self, events: tuple[MidiEvent, ...]) -> tuple[MidiEvent, ...]:
        return self._measure({
            min(self.pulses_per_bar * 4 - 1, round(event.beat * self.pulses_per_bar)): self.velocity
            for event in events if event.on
        })

    def transposed(self, semitones: int) -> Percussionist:
        return replace(self, instrument=self.instrument.transposed(semitones))

    def voice_measure(
        self, events: tuple[MidiEvent, ...], ambient: AmbientSound, start_beat: float
    ) -> tuple[MidiEvent, ...]:
        return events

    def anchor_velocity(self, step: int) -> int:
        # Six-pulse bars are grouped into two sets of three pulses.
        if self.pulses_per_bar == 6 and step % 12:
            return round(self.velocity * 0.8)
        return self.velocity

    def follow_measure(self, events: tuple[MidiEvent, ...]) -> tuple[MidiEvent, ...]:
        return tuple(replace(event, pitch=self.pitches[0]) for event in events)

    def _measure(self, hits: dict[int, int]) -> tuple[MidiEvent, ...]:
        events = []
        for index, (step, velocity) in enumerate(sorted(hits.items())):
            pitch = self.pitches[index % len(self.pitches)]
            events.extend(self.hit(step / self.pulses_per_bar, pitch, velocity))
        return tuple(events)

    def closing_hit(self, beat: float) -> tuple[MidiEvent, MidiEvent]:
        return self.hit(beat, self.pitches[0], self.velocity)

    @staticmethod
    def hit(beat: float, pitch: int, velocity: int) -> tuple[MidiEvent, MidiEvent]:
        return MidiEvent(beat, pitch, velocity, True), MidiEvent(beat + 0.1, pitch, 0, False)


@dataclass(frozen=True)
class PercussionTake:
    """Render a percussionist's complete MIDI take through its instrument."""

    player: Percussionist
    events: tuple[MidiEvent, ...]
    piece: Piece

    def perform(self, direction: PerformanceDirection, sample_rate: int) -> np.ndarray:
        audio = self.player.instrument.render(self.events, self.piece, sample_rate)
        return audio[:round(direction.duration_seconds * sample_rate)]
