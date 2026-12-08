"""Chord-aware piano comping and double-time tenor phrasing."""

from random import Random

from ..ambient_sound import AmbientSound
from ..musical_material import Note


def _scale(chord: tuple[int, ...]) -> set[int]:
    root = chord[0]
    thirds = {pitch % 12 for pitch in chord}
    third = 3 if (root + 3) % 12 in thirds else 4
    seventh = 10 if third == 3 or (root + 10) % 12 in thirds else 11
    return {(root + interval) % 12 for interval in (0, 2, third, 5, 7, 9, seventh)}


def _quartal_voicing(chord: tuple[int, ...], previous: int) -> tuple[int, ...]:
    scale = _scale(chord)
    roots = [
        pitch for pitch in range(58, 68)
        if all((pitch + interval) % 12 in scale for interval in (0, 5, 10))
    ]
    root = min(roots, key=lambda pitch: abs(pitch - previous))
    shell = (
        min((pitch for pitch in range(44, 58) if pitch % 12 == tone % 12),
            key=lambda pitch: abs(pitch - anchor))
        for tone, anchor in ((chord[1], 48), (chord[-1], 55))
    )
    return (*sorted(shell), root, root + 5, root + 10)


def piano_comp(ambient: AmbientSound, start_bar: int, bars: int, rng: Random) -> tuple[Note, ...]:
    patterns = ((0, 1.5, 3.5), (0.5, 2, 3.5), (1, 2.5), (0, 2, 2.75))
    previous = 62
    notes = []
    for bar in range(start_bar, start_bar + bars):
        start = bar * 4
        pattern = rng.choice(patterns)
        for index, offset in enumerate(pattern):
            beat = start + offset
            chord = ambient.chord_at(beat)
            voicing = _quartal_voicing(chord, previous)
            previous = voicing[2]
            duration = rng.choice((0.28, 0.38, 0.45))
            if ambient.chord_at(beat + duration) != chord:
                duration = min(duration, 0.25)
            if index:
                voicing = voicing[2:]
            notes.extend(Note(pitch, beat, duration, 83 if index == 0 else 76) for pitch in voicing)
    return tuple(notes)


def sax_double_time(ambient: AmbientSound, start_bar: int, bars: int, rng: Random) -> tuple[Note, ...]:
    holes = ((3, 7, 11), (0, 6, 14), (3, 8, 15), (1, 7, 13))
    motif: list[int] = []
    previous = 69
    notes = []
    for bar in range(bars):
        if bar % 4 == 0:
            motif = rng.choices((-3, -2, -1, 1, 2, 3), k=8)
        rests = rng.choice(holes)
        end = 13 if bar % 4 == 3 or bar == bars - 1 else 16
        for step in (step for step in range(end) if step not in rests):
            beat = (start_bar + bar) * 4 + step / 4
            chord = ambient.chord_at(beat)
            strong = step % 4 == 0
            tones = {pitch % 12 for pitch in chord} if strong else _scale(chord)
            move = motif[(step + 2 * (bar % 4)) % len(motif)]
            target = previous + move
            pitch = min(
                (pitch for pitch in range(59, 85) if pitch % 12 in tones and pitch != previous),
                key=lambda pitch: (abs(pitch - target), -move * pitch),
            )
            previous = pitch
            notes.append(Note(pitch, beat, 0.22, 101 if strong else 89))
    return tuple(notes)
