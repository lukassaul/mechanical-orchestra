from pathlib import Path

from mechanical_orchestra.ambient_sound import AmbientSound
from mechanical_orchestra.core import Conductor
from mechanical_orchestra.instrumentalists.percussion import PercussionDirection
from mechanical_orchestra.musical_material import MidiEvent
from mechanical_orchestra.musicxml import load_lead_sheet
from mechanical_orchestra.take3 import create_melody_players
from mechanical_orchestra.take4 import DEFAULT_SCORE, build_take4


ROOT = Path(__file__).resolve().parents[1]
SCORE = load_lead_sheet(ROOT / DEFAULT_SCORE)
FONT = Path("unused.sf2")


def test_take4_plays_the_written_melody_and_harmony_for_sixteen_bars():
    composition = build_take4(Conductor(), SCORE, FONT, PercussionDirection(), seed=0)
    takes = {track.name: track.instrumentalist for track in composition.tracks}
    sax, organ = takes["tenor-sax1"], takes["organ1"]

    assert SCORE.piece.bars == 16
    assert all(take.piece == SCORE.piece for take in takes.values())
    assert [(event.beat, event.pitch) for event in sax.events if event.on] == [
        (note.start_beat, note.pitch) for note in SCORE.melody
    ]
    assert [(event.beat, event.pitch) for event in sax.events if not event.on] == [
        (note.start_beat + note.duration_beats, note.pitch) for note in SCORE.melody
    ]
    assert {(event.beat, event.pitch) for event in organ.events if event.on} == {
        (change.start_beat, pitch) for change in SCORE.chords for pitch in change.pitches
    }

    ambient = AmbientSound(11, chords=SCORE.chords)
    marimba = takes["marimba1"]
    assert all(event.pitch % 12 in {pitch % 12 for pitch in ambient.chord_at(event.beat)}
               for event in marimba.events if event.on)


def test_melody_attack_reads_the_chord_change_and_keeps_its_pitch_through_release():
    ambient = AmbientSound(11, chords=SCORE.chords)
    marimba = create_melody_players(FONT, 11)[0]
    riff = (
        MidiEvent(1, 60, 90, True), MidiEvent(2.5, 60, 0, False),
        MidiEvent(3, 60, 90, True), MidiEvent(3.5, 60, 0, False),
    )
    assert [event.pitch for event in marimba.voice_measure(riff, ambient, 0)] == [59, 59, 60, 60]
