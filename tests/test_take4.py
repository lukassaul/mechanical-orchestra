from pathlib import Path
from random import Random

from mechanical_orchestra.ambient_sound import AmbientSound
from mechanical_orchestra.core import Conductor, Dynamics
from mechanical_orchestra.instrumentalists.percussion import PercussionDirection
from mechanical_orchestra.musical_material import MidiEvent
from mechanical_orchestra.musicxml import load_lead_sheet
from mechanical_orchestra.take3 import create_melody_players
from mechanical_orchestra.take4 import BREAK_HITS, DEFAULT_SCORE, INTRO_BARS, build_take4


ROOT = Path(__file__).resolve().parents[1]
SCORE = load_lead_sheet(ROOT / DEFAULT_SCORE)
FONT = Path("unused.sf2")
INTRO_BEATS = INTRO_BARS * SCORE.piece.beats_per_bar
BREAK_BEAT = INTRO_BEATS + SCORE.piece.total_beats
SOLO_BEAT = BREAK_BEAT + 4 * len(BREAK_HITS)
SECOND_BREAK_BEAT = SOLO_BEAT + SCORE.piece.total_beats
RETURN_BEAT = SECOND_BREAK_BEAT + 4 * len(BREAK_HITS)
ENDING_BEAT = RETURN_BEAT + SCORE.piece.total_beats


def test_straight_take4_plays_the_written_notes_after_the_rhythm_intro():
    composition = build_take4(Conductor(), SCORE, FONT, PercussionDirection(solo=1), seed=0)
    takes = {track.name: track.instrumentalist for track in composition.tracks}
    sax, organ = takes["tenor-sax1"], takes["organ1"]

    assert SCORE.piece.bars == 16
    assert all(take.piece.total_beats == ENDING_BEAT + 8 for take in takes.values())
    assert any(event.on and event.beat < INTRO_BEATS for event in takes["kick1"].events)
    assert all(event.beat >= INTRO_BEATS for take in takes.values()
               if not take.player.instrument.drums and take.player.name != "walking-bass1"
               for event in take.events)
    ambient = AmbientSound(11, chords=SCORE.chords)
    for start, end in ((INTRO_BEATS, BREAK_BEAT), (RETURN_BEAT, ENDING_BEAT)):
        assert [(event.beat, event.pitch) for event in sax.events
                if event.on and start <= event.beat < end] == [
            (start + note.start_beat, note.pitch) for note in SCORE.melody
        ]
        assert [(event.beat, event.pitch) for event in sax.events
                if not event.on and start < event.beat <= end] == [
            (start + note.start_beat + note.duration_beats, note.pitch) for note in SCORE.melody
        ]
        assert {(event.beat, event.pitch) for event in organ.events
                if event.on and start <= event.beat < end} == {
            (start + change.start_beat, pitch) for change in SCORE.chords for pitch in change.pitches
        }
        assert all(event.pitch % 12 in {pitch % 12 for pitch in ambient.chord_at(event.beat - start)}
                   for event in takes["marimba1"].events if event.on and start <= event.beat < end)


def test_take4_interprets_the_melody_and_varies_every_players_attacks():
    composition = build_take4(Conductor(), SCORE, FONT, PercussionDirection(), seed=0)
    takes = {track.name: track.instrumentalist for track in composition.tracks}
    written = {note.start_beat + INTRO_BEATS: note.pitch for note in SCORE.melody}
    played = {event.beat: event.pitch for event in takes["tenor-sax1"].events
              if event.on and INTRO_BEATS <= event.beat < BREAK_BEAT}
    assert played.keys() < written.keys()
    intervals = {pitch - written[beat] for beat, pitch in played.items()}
    assert min(intervals) < 0 < max(intervals)
    assert all(abs(interval) <= 2 for interval in intervals)
    assert played[min(written)] == written[min(written)]
    assert played[max(written)] == written[max(written)]
    for take in takes.values():
        velocities = [event.velocity for event in take.events if event.on]
        assert all(first != second for first, second in zip(velocities, velocities[1:]))


def test_walk_breakdown_and_five_hit_ending():
    composition = build_take4(Conductor(), SCORE, FONT, PercussionDirection(), seed=0)
    takes = {track.name: track.instrumentalist for track in composition.tracks}
    bass = takes["walking-bass1"]
    walking_beats = [*range(BREAK_BEAT), *range(SOLO_BEAT, SECOND_BREAK_BEAT),
                     *range(RETURN_BEAT, ENDING_BEAT)]
    walking = [
        event for event in bass.events if event.on and (
            event.beat < BREAK_BEAT or SOLO_BEAT <= event.beat < SECOND_BREAK_BEAT
            or RETURN_BEAT <= event.beat < ENDING_BEAT
        )
    ]
    assert [event.beat for event in walking] == walking_beats
    assert all(28 <= event.pitch <= 48 for event in walking)
    attacks = {event.beat: event.pitch for event in walking}
    for start in (INTRO_BEATS, SOLO_BEAT, RETURN_BEAT):
        assert attacks[start] % 12 == 11  # Bmaj7
        assert attacks[start + 2] % 12 == 2  # D7 at beat 3

    for take in takes.values():
        for start, end in ((BREAK_BEAT, SOLO_BEAT), (SECOND_BREAK_BEAT, RETURN_BEAT)):
            stabs = [start + 4 * bar + hit for bar, hits in enumerate(BREAK_HITS) for hit in hits]
            assert [event.beat for event in take.events if event.on and start <= event.beat < end] == stabs
        assert [event.beat for event in take.events if event.on and event.beat >= ENDING_BEAT] == [
            *range(ENDING_BEAT, ENDING_BEAT + 5)
        ]


def test_tenor_solos_for_a_full_chorus_over_syncopated_quartal_piano_comping():
    composition = build_take4(Conductor(), SCORE, FONT, PercussionDirection(), seed=0)
    takes = {track.name: track.instrumentalist for track in composition.tracks}
    sax, piano = takes["tenor-sax1"], takes["grand-piano1"]
    ambient = AmbientSound(11, chords=SCORE.chords)
    assert piano.player.instrument.program == 0
    sax_notes = [event for event in sax.events if event.on and SOLO_BEAT <= event.beat < SECOND_BREAK_BEAT]
    assert len(sax_notes) >= 16 * 10
    assert {int((event.beat - SOLO_BEAT) // 4) for event in sax_notes} == set(range(16))
    assert all(event.beat * 4 == round(event.beat * 4) for event in sax_notes)
    assert all(event.pitch % 12 in {pitch % 12 for pitch in ambient.chord_at(event.beat - SOLO_BEAT)}
               for event in sax_notes if event.beat % 1 == 0)
    assert not any(event.on and SOLO_BEAT <= event.beat < SECOND_BREAK_BEAT
                   for event in takes["organ1"].events)

    voicings = {}
    for event in piano.events:
        if event.on and SOLO_BEAT <= event.beat < SECOND_BREAK_BEAT:
            voicings.setdefault(event.beat, []).append(event.pitch)
    assert {int((beat - SOLO_BEAT) // 4) for beat in voicings} == set(range(16))
    assert any(beat % 1 for beat in voicings)
    for pitches in voicings.values():
        bottom, middle, top = sorted(pitches)[-3:]
        assert middle - bottom == top - middle == 5


def test_conductor_velocity_suggestions_can_raise_or_lower_a_phrase():
    dynamics = Dynamics(bar_offsets=(-20, 20), spread=5)
    rng = Random(0)
    assert 55 <= dynamics.choose(80, 0, None, rng) <= 65
    assert 95 <= dynamics.choose(80, 1, None, rng) <= 105


def test_melody_attack_reads_the_chord_change_and_keeps_its_pitch_through_release():
    ambient = AmbientSound(11, chords=SCORE.chords)
    marimba = create_melody_players(FONT, 11)[0]
    riff = (
        MidiEvent(1, 60, 90, True), MidiEvent(2.5, 60, 0, False),
        MidiEvent(3, 60, 90, True), MidiEvent(3.5, 60, 0, False),
    )
    assert [event.pitch for event in marimba.voice_measure(riff, ambient, 0)] == [59, 59, 60, 60]
