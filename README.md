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

The 18 percussionists enter gradually, starting with kick and hi-hat. The groove players improvise one bar at a time, repeat their patterns, and sometimes borrow another player's previous bar. Nine accent voices, including vibraslap, güiro, and cuíca, make occasional single hits after their entrances. Three toms share every onset while playing different pitches. The conductor ends the piece with all 18 players striking five quarter notes in unison.

Nine players count four pulses per bar, and nine count six in two groups of three. Both groups share the same barlines. `--bpm` sets the tempo of the four-pulse group and determines the shared bar length. When a player borrows a rhythm, it rounds the borrowed hits to its own grid.

The demo writes `ensemble2.wav`. Set `--solo 1` for straight rhythms or `--solo 10` for more offbeats and two-bar repeats in the groove. Use `--repeat-bars` to override the repeat length for groove players and `--output` to choose the WAV path.

The demo looks for GeneralUser GS first, then Debian's TimGM6mb SoundFont if installed. Use `--soundfont` to supply a different file.

## Next milestones

1. Expand the timeline to support tempo maps, bars, beats, and meter.
2. Add discoverable controls and capability descriptions.
3. Add a performance repository and dependency-aware generation.
4. Experiment with musically capable, improvising instrumentalists.

The first milestone is intentionally deterministic and single-threaded. The musical intelligence will evolve independently of the audio engine.
