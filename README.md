![DRMS percussion synth for Tracker+ and Tracker Mini. The grid shows the 16 steps of the 808 groove.](assets/drms.png)

# DRMS 0.10.1

DRMS is a drum synth for **Polyend Tracker+ and Tracker Mini** with [Tracker Community Edition](https://github.com/polyend/tracker-ce). It synthesizes every hit on the device. One Tracker voice plays up to four hits at once.

Choose from **142 sounds and 46 kits**. Put any sound in any of the nine slots. Try a bell, a pluck or a chord in slot 9 to play a melody over the drums.

[**Hear the new macros · 25 s**](assets/drms-macros.mp3?raw=true) · [Hear six kits · 28 s](assets/drms-demo.mp3?raw=true) · [Install](INSTALL.md#install) · [Build from source](#build-on-macos)

## Play the whole kit with three macros

Load **808** and turn **M6** from left to right. The kick gains weight, the snare wires rattle and a single clap becomes a crowd. Return M6 to centre to hear the original kit again.

Each sound has three character knobs. **M4, M5 and M6** move those knobs across all nine slots. Each drum starts from its own setting.

| Macro | Control | 808 kick | 808 snare | 808 clap |
|:---|:---|:---|:---|:---|
| M4 | Kit A · first knob | Punch | Snap | Spread |
| M5 | Kit B · second knob | Click | Shell | Tone |
| M6 | Kit C · third knob | Weight | Rattle | Crowd |

[**Listen to the macro demo**](assets/drms-macros.mp3?raw=true). Each groove plays four times: **centre → −70 → +70 → centre**. The demo matches the levels so you hear the change in tone.

| Start | Kit | Macro |
|:---|:---|:---|
| 0:00 | 808 | M4 · Kit A |
| 0:08 | Top Floor | M5 · Kit B |
| 0:15.5 | Hand to Hand | M6 · Kit C |

**M1** controls Decay Scale, **M2** controls Squash and **M3** controls Drive. [See the full macro controls](INSTALL.md#kit-macros).

> **Upgrading from an older version?** Back up your patches before you [update DRMS](INSTALL.md#update-or-remove). Older patches keep their macro assignments. Voice Sleep resets to On. Load a new factory kit to try the new assignments.

## Hear the kits

The grid above shows the 808 groove. Each groove plays twice in the [six-kit demo](assets/drms-demo.mp3?raw=true). The audio comes from the DRMS plugin in an ARM emulator.

| Time | Kit | BPM | Listen for |
|:---|:---|---:|:---|
| 0:00 | **808** | 120 | A round kick, alternating hats and a pitched floor tom |
| 0:04 | **Roller** | 170 | Broken kicks and a wire snare over fast hats |
| 0:07 | **Sunday Dub** | 72 | A long tom bend and a filtered organ |
| 0:14 | **Foundry** | 126 | An iron bell and a crash over a low, distorted kick |
| 0:18 | **Ghost Choir** | 82 | Four synthetic voices trading phrases |
| 0:24 | **Save Point** | 150 | A laser kick and an arcade melody |

### Eight hybrid kits

[**Hear all eight · MP3, 37 seconds**](assets/drms-hybrids.mp3?raw=true)

**Hand to Hand** puts a single clap on the left and a crowd on the right. **Below Deck** pairs a heavy sub kick with descending chords. **Top Floor** rolls its chords the other way. [Try all eight](INSTALL.md#try-the-hybrids).

The 808 matches **Init Patch**. The other 45 kits use the third knob to shape individual sounds. After the build, open `build/audition/kits/index.html` to compare each kit with its third knobs at 50%.

### Six more ways to make a drum sound

[**Hear the six DRMS instruments kits · MP3, 28 seconds**](assets/drms-originals.mp3?raw=true)

Dead Room (0:00), Loose Change (0:05), Palm Reader (0:09), Night Ferry (0:14), Glass House (0:20) and Tin Spring (0:24). Each groove plays twice, with levels matched for comparison. This recording and the six-kit demo use the kits before the 0.9 edits.

These six sources add 42 sounds. Try **Dead Room** for a muffled snare and a picked bass, or **Night Ferry** for a minor chord over a spring and a hiss. [Try all six kits](INSTALL.md#try-the-new-instruments) or search for **DRMS instruments** in the listening desk.

| Source | Try | What to listen for |
|---|---|---|
| Membrane | Tea Towel | Cloth shortens the drum ring while the wires still buzz. |
| Particles | Seed Pod | Throw opens up the space between individual impacts. |
| Metal | Bell & Bow | Position takes you from a clear ping to an edge wash. |
| Contact | Finger Snap | Cup changes the hollow knock behind the fingertip. |
| String | Palm Bass | The palm damps the upper harmonics before the low note. |
| Chord | Dub Chord | Voicing brings in a seventh, then a ninth, without taking a second drum slot. |

## Play your first kit

DRMS 0.10.1 passed the [desktop checks](REPORT.md). Hardware testing of the new controls is still pending.

1. [Build the install ZIP](#build-on-macos).
2. Back up your SD card. Follow the [installation guide](INSTALL.md#install) for your card’s `System` or `.system` folder.
3. Open **DRMS → Load Patch → Previews**. Highlight **Roller**.
4. Hold **Preview** to hear one pass. Release early to stop new hits.
5. Go up one folder. Load **Roller** there to play the drums yourself.

To save a groove with a custom kit, select a rhythm under **Voice → Preview**. Save the patch under a new name. The rhythm uses your sounds and its own tempo.

> **Before you sequence:** With Preview on, *any* MIDI 60 triggers the groove. MIDI 61 still plays the kick. The regular kits have Preview off.

### Build a kit

Open **Edit Patch → Voice**. The screen title reads **Kit**. The first nine rows show the sound on each note. Set **1 C5** to **Felt Kick** and **2 D5** to **Tea Towel**.

Open **Kick** to adjust **Beater**, **Pillow** and **Shell**, or **Snare** to adjust **Cloth**, **Wires** and **Tension**. All three names follow your sound choice. Each drum also has its own **Drive Send** and **Squash Send** below Filter.

### Try the third knob

Leave it at **50%** for the original sound. On **Clap**, turn **Crowd** left for one handclap or right for a cluster. On **Analog Kick**, change **Weight** without changing the click. On **Dub Chord**, turn **Strum** either way to hear the notes arrive in opposite orders.

After a build, open `build/audition/compare/index.html`. Play the five settings, then select **Change A & B** and play them again. The comparison matches energy so a louder hit does not win by default. The main gallery keeps the original levels for all 142 sounds.

### Roll a random kit

In **Edit Patch**, hold **Shift** and press **Init Patch**. Its label changes to **Randomize Patch**. Each press picks nine different sounds. The kick stays on C5, the snare on D5 and the two hats still choke each other. Try it on a pattern you already like.

Save any edits you want to keep before pressing it. When you get a kit you like, press **Save** and give it a name. Reloading that patch plays the same kit. [What changes on each roll](INSTALL.md#randomize-patch).

### Eight drums in one row

On Tracker+, open **Config → Project Settings**. Set **Notes scale** to **Major**, **Root note** to **C4** and **Notes layout** to **7**. These settings affect the whole project.

In **Edit Patch**, use the eight pads on the right, one row up from the bottom. Here is the 808 layout:

| C5 | D5 | E5 | F5 | G5 | A5 | B5 | C6 |
|:--:|:--:|:--:|:--:|:--:|:--:|:--:|:--:|
| Kick | Snare | Closed hat | Open hat | Clap | Cowbell | Cymbal | Rim |

MIDI notes below 60 or above 72 play slot 9 at different pitches. See the [full MIDI map](INSTALL.md#play) for the other keys.

### Play the same pattern three ways

1. Load the 808. Alternate soft and loud snare hits. Turn up **Voice → Touch** to bring out more wire snap on accents.
2. Enable **Strokes**. Substitute D♯5 for a snare hit or G♯5 for a clap. The clap adds a grace note without a second voice.
3. Turn **Voice → Grip** from tight to loose. The hats open up and the clap spreads while the kick stays put.

Try **Knob Mode → Morph** for a different sweep on each sound. Turn up **Saturate** to soften peaks across the whole kit. [See the five alternate strokes and control ranges.](INSTALL.md#expression)

### Shape a hit

- **Add a click.** Load the 909 kick. Compare **Pitch Env** at Off and +24 semitones with **Pitch Decay** at 12 ms. The tail stays in tune.
- **Stretch a bend.** In Sunday Dub, slot 8 drops eight semitones over 59 ms. Shorten **Pitch Decay** without changing the drum’s length.
- **Duck the hats.** Turn up **Squash**. Set **Kick → Squash Send** to zero. The kick controls the compressor but stays dry.
- **Distort one drum.** Set the other slots’ **Drive Send** controls to zero. Turn up **Drive** from tape saturation through overdrive to fuzz.

## Build on macOS

Install Xcode Command Line Tools, Git, Make, Python 3 with `venv` and `pip`, `unzip` and librsvg (`brew install librsvg`). Apple Silicon also needs Rosetta 2 for the Arm compiler.

To build the plugin, install ZIP and listening desk, run:

```sh
git clone https://github.com/shawnroos/tracker-drms.git
cd tracker-drms
./dependencies.sh
make verify
open build/audition/index.html
```

| Output | Contents |
|:---|:---|
| `dist/DRMS-0.10.1.zip` | The plugin, 46 kits, 46 preview copies, installation guide and license |
| `build/audition/index.html` | Offline listening desk with kit search, a shortlist, pitch comparisons and control sweeps |
| `build/DRMS.psyn` | The plugin alone |

The build uses [Tracker CE at 24e7d40](https://github.com/polyend/tracker-ce/tree/24e7d401c815c6336936ddaae8dbd4f7a5e30388) and GNU Arm Embedded 10.3-2021.10. Run `make mutants` to check that the tests catch deliberate faults.

## Credits

DRMS builds on the Tracker macro oscillator port and the Mote verification tools. The sound sources use Plaits and stmlib by Émilie Gillet (Mutable Instruments). Polyend and Tracker CE contributors provide the firmware, SDK and patch definitions.

[MIT license](LICENSE) · [Upstream notice](third_party/mi/NOTICE.md) · [DSP changes](third_party/mi/PATCHES.md) · [Drum icons](assets/icons)
