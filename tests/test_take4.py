from pathlib import Path
from random import Random

from mechanical_orchestra.ambient_sound import AmbientSound
from mechanical_orchestra.core import Conductor, Dynamics
from mechanical_orchestra.instrumentalists.percussion import PercussionDirection
from mechanical_orchestra.musical_material import MidiEvent
from mechanical_orchestra.musicxml import load_lead_sheet
from mechanical_orchestra.take3 import create_melody_players
from mechanical_orchestra.take4 import DEFAULT_SCORE, INTRO_BARS, build_take4


ROOT = Path(__file__).resolve().parents[1]
SCORE = load_lead_sheet(ROOT / DEFAULT_SCORE)
FONT = Path("unused.sf2")
INTRO_BEATS = INTRO_BARS * SCORE.piece.beats_per_bar


def test_straight_take4_plays_the_written_notes_after_the_rhythm_intro():
    composition = build_take4(Conductor(), SCORE, FONT, PercussionDirection(solo=1), seed=0)
    takes = {track.name: track.instrumentalist for track in composition.tracks}
    sax, organ = takes["tenor-sax1"], takes["organ1"]

    assert SCORE.piece.bars == 16
    assert all(take.piece.bars == SCORE.piece.bars + INTRO_BARS for take in takes.values())
    assert any(event.on and event.beat < INTRO_BEATS for event in takes["kick1"].events)
    assert all(event.beat >= INTRO_BEATS for take in takes.values()
               if not take.player.instrument.drums for event in take.events)
    assert [(event.beat, event.pitch) for event in sax.events if event.on] == [
        (INTRO_BEATS + note.start_beat, note.pitch) for note in SCORE.melody
    ]
    assert [(event.beat, event.pitch) for event in sax.events if not event.on] == [
        (INTRO_BEATS + note.start_beat + note.duration_beats, note.pitch) for note in SCORE.melody
    ]
    assert {(event.beat, event.pitch) for event in organ.events if event.on} == {
        (INTRO_BEATS + change.start_beat, pitch) for change in SCORE.chords for pitch in change.pitches
    }

    ambient = AmbientSound(11, chords=SCORE.chords)
    marimba = takes["marimba1"]
    assert all(event.pitch % 12 in {pitch % 12 for pitch in ambient.chord_at(event.beat - INTRO_BEATS)}
               for event in marimba.events if event.on)


def test_take4_interprets_the_melody_and_varies_every_players_attacks():
    composition = build_take4(Conductor(), SCORE, FONT, PercussionDirection(), seed=0)
    takes = {track.name: track.instrumentalist for track in composition.tracks}
    written = {note.start_beat + INTRO_BEATS: note.pitch for note in SCORE.melody}
    played = {event.beat: event.pitch for event in takes["tenor-sax1"].events if event.on}
    assert played.keys() < written.keys()
    intervals = {pitch - written[beat] for beat, pitch in played.items()}
    assert min(intervals) < 0 < max(intervals)
    assert all(abs(interval) <= 2 for interval in intervals)
    assert played[min(written)] == written[min(written)]
    assert played[max(written)] == written[max(written)]
    for take in takes.values():
        velocities = [event.velocity for event in take.events if event.on]
        assert all(first != second for first, second in zip(velocities, velocities[1:]))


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
