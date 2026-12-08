"""Pitched riffs and sustained phrases with the percussionists' rhythm rules."""

from dataclasses import dataclass, replace
from random import Random
from typing import Mapping

from ..ambient_sound import AmbientSound
from ..musical_material import MidiEvent
from .percussion import PercussionDirection, Percussionist


@dataclass(frozen=True)
class MelodyRiffPlayer(Percussionist):
    pitch_weights: tuple[int, int, int, int] = (70, 10, 10, 10)
    preferred_rhythms: tuple[str, ...] = ()
    sustain_weights: tuple[int, int, int] = (100, 0, 0)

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
        rhythms = ambient.rhythms(self.name) if ambient is not None else []
        if direction.solo > 1 and rhythms and rng.random() < 0.30:
            preferred = [rhythm for name, rhythm in rhythms if name in self.preferred_rhythms]
            rhythm = rng.choice(preferred) if preferred and rng.random() < 0.75 else rng.choice(rhythms)[1]
            measure = self.borrow_measure(rhythm)
        else:
            measure = super().choose_measure(direction, {}, rng, entering=entering)

        home = self.pitches[0]
        if ambient is not None:
            home += (ambient.tonic - home + 6) % 12 - 6
        choices = (home, home - 1, home + 2, home + 7)
        events = []
        for event in measure:
            if event.on:
                pitch = rng.choices(choices, weights=self.pitch_weights)[0]
                events.extend(self.hit(event.beat, pitch, event.velocity))
        if direction.hold_notes and any(self.sustain_weights[1:]):
            bars = rng.choices((0, 1, 2), weights=self.sustain_weights)[0]
            if bars:
                attack = replace(events[0], beat=0)
                return attack, MidiEvent(4 * bars, attack.pitch, 0, False)
        return tuple(events)

    def transposed(self, semitones: int) -> "MelodyRiffPlayer":
        return replace(self, pitches=(self.pitches[0] + semitones,))

    def voice_measure(
        self, events: tuple[MidiEvent, ...], ambient: AmbientSound, start_beat: float
    ) -> tuple[MidiEvent, ...]:
        pitches: dict[int, int] = {}
        voiced = []
        for event in events:
            if event.on:
                chord = ambient.chord_at(start_beat + event.beat)
                pitch_classes = {pitch % 12 for pitch in chord}
                nearby = range(max(0, event.pitch - 6), min(127, event.pitch + 6) + 1)
                pitches[event.pitch] = min(
                    (pitch for pitch in nearby if pitch % 12 in pitch_classes),
                    key=lambda pitch: abs(pitch - event.pitch),
                    default=event.pitch,
                )
            voiced.append(replace(event, pitch=pitches.get(event.pitch, event.pitch)))
        return tuple(voiced)
