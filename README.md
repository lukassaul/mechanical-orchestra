# Mechanical Orchestra

A programmable orchestra of composers, conductors, instrumentalists, and instruments.

## Architecture

- **Composer** selects resources from instrument and instrumentalist factories and creates a Composition.
- **Conductor** executes the Composition, directing performers and assembling their audio on a multitrack timeline.
- **Instrumentalist** interprets musical instructions and operates an Instrument.
- **Instrument** generates audio, whether by MIDI synthesis, samples, algorithms, or a nested orchestra.
- **Factories** are libraries of available implementations, not intelligent performance coordinators.

Audio is the common output. MIDI is an optional internal representation of an instrument or performance.

## Quick start

Requires Python 3.11+.

```bash
python -m pip install -e ".[dev]"
python -m mechanical_orchestra.demo
pytest
```

The demo writes `mechanical_orchestra_demo.wav` using synthetic tones and a gong-like sound. It requires no SoundFont or external synthesizer.

## Install the GeneralUser GS SoundFont

```bash
python scripts/install_soundfonts.py
```

This downloads the official `GeneralUser-GS.sf2` to `assets/soundfonts/`. SoundFont binaries are ignored by Git. Use `--force` to redownload. See [SoundFont notes](assets/soundfonts/README.md) for provenance and licensing.

## Ensemble2

On Debian, install FluidSynth and the TimGM6mb SoundFont:

```bash
sudo apt install python3-venv libfluidsynth3 timgm6mb-soundfont
```

With the native FluidSynth library installed, run from the repository root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[midi]'
.venv/bin/python -m mechanical_orchestra.ensemble2 --bars 32 --bpm 120 --solo 5 --volume 0.75 --seed 0
```

The 18 percussionists enter gradually, starting with kick and hi-hat. Once they enter, the groove players play in every bar. They improvise one bar at a time, repeat their patterns, and sometimes borrow another player's previous bar. Nine accent voices, including vibraslap, güiro, and cuíca, make occasional single hits and rest for up to three consecutive bars. Three toms share every onset while playing different pitches. All 18 players are active in the final groove bar before the conductor cues five quarter-note hits in unison.

Nine players count four pulses per bar, and nine count six in two groups of three. Both groups share the same barlines. `--bpm` sets the tempo of the four-pulse group and determines the shared bar length. When a player borrows a rhythm, it rounds the borrowed hits to its own grid.

The demo writes `ensemble2.wav`. Set `--solo 1` for straight rhythms or `--solo 10` for more offbeats and two-bar repeats in the groove. Use `--repeat-bars` to override the repeat length for groove players and `--output` to choose the WAV path.

The demo looks for GeneralUser GS first, then Debian's TimGM6mb SoundFont if installed. Use `--soundfont` to supply a different file.

## Take2

```bash
.venv/bin/python -m mechanical_orchestra.take2
```

The 21 players open with one sixteenth note each in succession, then play 16 bars together. Nine players count four pulses per bar, nine count six, and the bongo, tambourine, and handclap count two. After a one-beat stop, the players take turns striking eighth notes, then one seeded random player takes a two-bar double-time solo. The full ensemble returns for another 16 bars down a whole step and closes with five hits in unison.

The command writes `take2.wav`. Use `--seed` to try a different soloist and groove, and `--soundfont` to select a SoundFont.

## Take3

```bash
.venv/bin/python -m mechanical_orchestra.take3 --key E
```

Take3 adds marimba, pizzicato strings, muted trumpet, electric piano, piccolo, organ, and violin to the 21-player Take2 rhythm section. Piccolo, organ, and violin sometimes stretch a note across one or two measures. The melody players choose pitches around the conductor's key, repeat riffs, and can borrow rhythms from any earlier measure in the ambient sound history. Written notes from the conductor take precedence for the specified measure, including while a note is held.

The command writes `take3.wav`. The ensemble returns from the double-time solo a whole step higher, including the drum tuning, and all 28 players close with five hits.

## Take4

```bash
.venv/bin/python -m mechanical_orchestra.take4
```

Take4 uses the 16-bar `scores/giant_steps_draft.musicxml` lead sheet. The rhythm section opens with four bars, including an upright bass walking in quarter notes. The tenor sax interprets the written melody by occasionally leaving out a note or moving it up or down a step. The organ plays the written changes, and each improvised pitched attack uses the chord sounding at that beat. Held notes keep their attack pitch until release.

The acoustic grand comps with syncopated stacks of fourths and lower chord tones. After the head and four bars of ensemble hits, the tenor takes a full 16-bar double-time solo over the changes. Piano, drums, and walking bass back the solo. Four more bars of hits lead back into the melody, and the ensemble closes with five hits in unison.

The conductor suggests dynamics by bar. Each player varies its MIDI velocity around that suggestion and uses a different velocity on each successive attack. Use `--seed` for a different performance or `--solo 1` for the written tenor pitches and timing with the same dynamic variation. The command writes `take4.wav` at the score tempo. Use `--bpm 200` for a slower render.

## Next milestones

1. Expand the timeline to support tempo maps, bars, beats, and meter.
2. Add discoverable controls and capability descriptions.
3. Add a performance repository and dependency-aware generation.
4. Experiment with musically capable, improvising instrumentalists.

The first milestone is intentionally deterministic and single-threaded. The musical intelligence will evolve independently of the audio engine.
