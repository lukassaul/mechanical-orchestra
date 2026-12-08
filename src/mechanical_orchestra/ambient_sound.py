"""The current key and the music instrumentalists have heard so far."""

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Mapping

from .musical_material import ChordChange, MidiEvent


@dataclass
class AmbientSound:
    tonic: int
    chords: tuple[ChordChange, ...] = ()
    _measures: list[Mapping[str, tuple[MidiEvent, ...]]] = field(default_factory=list, init=False)

    def hear(self, measure: Mapping[str, tuple[MidiEvent, ...]]) -> None:
        self._measures.append(MappingProxyType(dict(measure)))

    @property
    def measures(self) -> tuple[Mapping[str, tuple[MidiEvent, ...]], ...]:
        return tuple(self._measures)

    def rhythms(self, listener: str) -> list[tuple[str, tuple[MidiEvent, ...]]]:
        return [
            (player, events)
            for measure in self._measures
            for player, events in sorted(measure.items())
            if player != listener and any(event.on for event in events)
        ]

    def chord_at(self, beat: float) -> tuple[int, ...]:
        for chord in reversed(self.chords):
            start = chord.start_beat if chord.start_beat is not None else (chord.start_bar - 1) * 4
            if start <= beat:
                return chord.pitches
        return ()
