# DRMS

A nine-slot drum kit for Tracker+ and Tracker Mini running Tracker Community Edition. Four hits can ring at once within one firmware voice. The 808 is the initial kit. There are 100 candidate sounds and five factory kits.

**Not tested on a real Tracker. No sound has been approved by ear.** The desktop checks verify routing, audio behaviour, file formats and estimated CPU cost. They cannot establish how the kit feels to play.

[Install and play](INSTALL.md) · [Checks and hardware checklist](REPORT.md) · [Icon sheet](assets/icons/index.html)

![Kick](assets/icons/kick.svg) ![Snare](assets/icons/snare.svg) ![Clap](assets/icons/clap.svg) ![Hat](assets/icons/hat.svg) ![Cowbell](assets/icons/cowbell.svg)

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
- `make audition` renders five kit demos from the emulated plugin, plus a dry hit and four five-position control sweeps per recipe from the native source. Sweeps use 750 ms per step; play the name for the full tail. Star candidates and save the shortlist before moving or rebuilding the gallery.
- `make release` creates and tests `dist/DRMS-0.1.0.zip`. `make verify` combines the build, tests, checks, gallery and release. `make mutants` separately tests whether deliberate changes are detected.
- `make clean` removes build products including the listening desk, not your SD card or the downloaded dependencies.

The parameter IDs and recipe order are patch data. Append rather than reorder them after release. The plugin does not load samples. The master path runs Drive, per-slot DJ filter, parallel Squash and Volume, in that order.

## Credits

Based on the Tracker macro oscillator port and the Mote build and verification tools. The sound sources use Plaits and stmlib by Émilie Gillet (Mutable Instruments). Polyend and Tracker CE contributors provide the firmware, SDK and patch definitions. See [LICENSE](LICENSE), the [upstream notice](third_party/mi/NOTICE.md) and [local DSP changes](third_party/mi/PATCHES.md).
