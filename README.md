# DRMS

A nine-slot drum kit for Tracker+ and Tracker Mini running Tracker Community Edition. Four hits can ring at once within one firmware voice. The 808 is the initial kit. There are 100 candidate sounds and 32 factory kits.

**Not tested on a real Tracker. No sound has been approved by ear.** The desktop checks verify routing, audio behaviour, file formats and estimated CPU cost. They cannot establish how the kit feels to play.

The eight analog kicks reinforce the low end from 6 to 100 ms. The original click and long decay stay intact. Laser Kick uses FM, and toms bypass the kick contour.

The 27 new kits cover dance floors, back rooms, hand percussion, machine shops and imaginary places. Try **Roller** at 170 BPM, **Junk Drawer** for tiny mechanical hits, or **Ghost Choir** for four synthetic voices. The gallery lets you search by sound, inspect each kit's lineup and save a shortlist. The device uses the six built-in drum icons; the gallery artwork is not installed on the Tracker.

[Install and play](INSTALL.md) · [Checks and hardware checklist](REPORT.md) · [Icon sheet](assets/icons/index.html)

![Kick](assets/icons/kick.svg) ![Snare](assets/icons/snare.svg) ![Clap](assets/icons/clap.svg) ![Hat](assets/icons/hat.svg) ![Cowbell](assets/icons/cowbell.svg)

## Kit previews

Open **Load Patch → Previews**, highlight a kit and hold **Preview** for its gallery groove. Release to stop new hits. For performance, load the matching kit one folder up. The ordinary kits and Init keep MIDI 60 as a kick.

To save a groove with your own kit, set **Voice → Preview** to a kit name and save under a new name. The rhythm uses your current sounds, levels and effects. With this setting enabled, any MIDI 60 triggers one pass. MIDI 61 still plays the kick. Set Preview to Off before sequencing normally.

Tracker CE sends a test note, not a dedicated browser event. It does not use the patch sequencer field on Tracker. DRMS builds the step data from `patches/kits.py` and `patches/themes.py`. A patch stores a groove selection, not audio or a Tracker sequence. The preview runs at its gallery tempo, independent of transport.

## Pitch drop

Each slot has two controls after Tune. **Pitch Env** sets how far above the tuned note the hit starts (Off to +48 semitones). **Pitch Decay** sets how quickly it falls back (1–100 ms). A fast drop makes a click. A longer one gives the drum a bend. Both settings latch at the strike, including queued hits. Attack and Decay still control loudness or model damping, not pitch.

The extra envelope runs alongside each sound’s own character controls. It moves drum resonance, oscillator pitch, the cowbell pair and filter, or the clap’s noise filter. Some sources already have pitch movement; Off removes only the extra drop. Upper notes can reach a model's pitch limit.

- **909:** +24 st / 12 ms on the kick, +6 st / 8 ms on the snare, no bend on the ride.
- **Sunday Dub:** the Deep Tom falls 8 semitones over 59 ms.
- **Ghost Choir:** small, slower bends on the voices. **Snow Globe** keeps the chime and glass melody steady.

The 808 and older patches start with the added pitch controls off. Changing Sound keeps your slot settings. In the listening desk, **Drop** plays the dry and suggested settings twice. Expand a kit to see which slots use a drop and the exact settings.

## Build on macOS

Use Xcode command-line tools, GNU Make, Python 3 with venv and pip, Git, unzip and librsvg (`brew install librsvg`). Apple Silicon needs Rosetta for the pinned x86_64 GNU Arm 10.3-2021.10 toolchain. Run from the repository root.

```sh
./dependencies.sh
make verify
make mutants
open build/audition/index.html
```

- `make` builds `build/DRMS.psyn`. The firmware pin is `24e7d401c815c6336936ddaae8dbd4f7a5e30388`.
- `make test` runs native sanitizer and catalogue tests. `make check` checks the linked ARM plugin, SDK routing, editor, CPU budget and patches.
- `make audition` renders 32 kit demos from the emulated plugin, plus a dry hit, a pitch-drop comparison and four five-position control sweeps per recipe from the native source. Sweeps use 750 ms per step; play the name for the full tail. Star candidates and save the shortlist before moving or rebuilding the gallery.
- `make release` creates and tests `dist/DRMS-0.3.0.zip`. `make verify` combines the build, tests, checks, gallery and release. `make mutants` separately tests whether deliberate changes are detected.
- `make clean` removes build products including the listening desk, not your SD card or the downloaded dependencies.

The parameter IDs, preview IDs and recipe order are patch data. Append rather than reorder them after release. The plugin does not load samples. The master path runs Drive, per-slot DJ filter, parallel Squash and Volume, in that order.

## Credits

Based on the Tracker macro oscillator port and the Mote build and verification tools. The sound sources use Plaits and stmlib by Émilie Gillet (Mutable Instruments). Polyend and Tracker CE contributors provide the firmware, SDK and patch definitions. See [LICENSE](LICENSE), the [upstream notice](third_party/mi/NOTICE.md) and [local DSP changes](third_party/mi/PATCHES.md).
