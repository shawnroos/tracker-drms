![DRMS percussion synth for Tracker+ and Tracker Mini. The grid shows the 16 steps of the 808 groove.](assets/drms.png)

**DRMS is a drum synth for the Polyend Tracker+ and Tracker Mini running [Tracker Community Edition](https://github.com/polyend/tracker-ce).** It synthesizes every hit on the device. One Tracker voice gives you nine drum slots and up to four simultaneous hits.

[**Listen to six kits · MP3, 28 seconds**](assets/drms-demo.mp3?raw=true) · [Install DRMS](INSTALL.md) · [Build from source](#build-on-macos)

## Hear the kits

The grid above shows the 808 groove. Each groove plays twice in the demo. The audio comes from the DRMS plugin in an ARM emulator.

| Time | Kit | BPM | Listen for |
|:---|:---|---:|:---|
| 0:00 | **808** | 120 | A round kick, alternating hats and a pitched floor tom |
| 0:04 | **Roller** | 170 | Broken kicks and a wire snare over fast hats |
| 0:07 | **Sunday Dub** | 72 | A long tom bend and a filtered organ |
| 0:14 | **Foundry** | 126 | An iron bell and a crash over a low, distorted kick |
| 0:18 | **Ghost Choir** | 82 | Four synthetic voices trading phrases |
| 0:24 | **Save Point** | 150 | A laser kick and an arcade melody |

Choose from **100 sounds and 32 kits**. Put any sound in any slot. Give slot 9 a voice, a bell or a pluck to play a melody alongside the drums.

## Play your first kit

DRMS 0.3.0 requires Tracker Community Edition. It passed the [desktop checks](REPORT.md). The new preview controls still need a hardware check.

1. [Build the install ZIP](#build-on-macos).
2. Back up your SD card. Follow the [installation guide](INSTALL.md) for your card’s `System` or `.system` folder.
3. Open **DRMS → Load Patch → Previews**. Highlight **Roller**.
4. Hold **Preview** to hear one pass. Release early to stop new hits.
5. Go up one folder. Load **Roller** there to play the drums yourself.

To save a groove with a custom kit, select a rhythm under **Voice → Preview**. Save the patch under a new name. The rhythm uses your sounds and its own tempo.

> **Before you sequence:** With Preview on, *any* MIDI 60 triggers the groove. MIDI 61 still plays the kick. The regular kits have Preview off.

### Eight drums in one row

On Tracker+, open **Config → Project Settings**. Set **Notes scale** to **Major**, **Root note** to **C4** and **Notes layout** to **7**. These settings affect the whole project.

In **Edit Patch**, use the eight pads on the right, one row up from the bottom. Here is the 808 layout:

| C5 | D5 | E5 | F5 | G5 | A5 | B5 | C6 |
|:--:|:--:|:--:|:--:|:--:|:--:|:--:|:--:|
| Kick | Snare | Closed hat | Open hat | Clap | Cowbell | Cymbal | Rim |

MIDI notes below 60 or above 72 play slot 9 at different pitches. See the [full MIDI map](INSTALL.md#play) for the other keys.

### Shape a hit

- **Add a click.** Load the 909 kick. Compare **Pitch Env** at Off and +24 semitones with **Pitch Decay** at 12 ms. The tail stays in tune.
- **Stretch a bend.** In Sunday Dub, slot 8 drops eight semitones over 59 ms. Shorten **Pitch Decay** without changing the drum’s length.
- **Duck the hats.** Turn up **Squash**. Set **Squash 1** to zero. The kick controls the compressor but stays dry.
- **Distort one drum.** Set the other slots’ **Drive** sends to zero. Turn up **Drive** from tape saturation through overdrive to fuzz.

## Build on macOS

Install Xcode Command Line Tools, Git, Make, Python 3 with `venv` and `pip`, `unzip` and librsvg (`brew install librsvg`). Apple Silicon also needs Rosetta 2 for the Arm compiler.

From the repository root:

```sh
./dependencies.sh
make verify
open build/audition/index.html
```

| Output | Contents |
|:---|:---|
| `dist/DRMS-0.3.0.zip` | The plugin, 32 kits, 32 preview copies, installation guide and license |
| `build/audition/index.html` | Offline listening desk with kit search, a shortlist, pitch comparisons and control sweeps |
| `build/DRMS.psyn` | The plugin alone |

The build uses [Tracker CE at 24e7d40](https://github.com/polyend/tracker-ce/tree/24e7d401c815c6336936ddaae8dbd4f7a5e30388) and GNU Arm Embedded 10.3-2021.10. Run `make mutants` to check that the tests catch deliberate faults.

## Credits

DRMS builds on the Tracker macro oscillator port and the Mote verification tools. The sound sources use Plaits and stmlib by Émilie Gillet (Mutable Instruments). Polyend and Tracker CE contributors provide the firmware, SDK and patch definitions.

[MIT license](LICENSE) · [Upstream notice](third_party/mi/NOTICE.md) · [DSP changes](third_party/mi/PATCHES.md) · [Drum icons](assets/icons)
