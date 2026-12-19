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

Choose from **142 sounds and 46 kits**. Put any sound in any slot. Give slot 9 a voice, a bell or a pluck to play a melody alongside the drums.

## Eight hybrid kits

[**Hear all eight · MP3, 37 seconds**](assets/drms-hybrids.mp3?raw=true)

**Hand to Hand** puts a single clap on the left and a crowd on the right. **Below Deck** pairs a heavy sub kick with descending chords. **Top Floor** rolls its chords the other way. [Try all eight](INSTALL.md#try-the-hybrids).

Version 0.9 also adjusts the third knobs on 37 familiar kits. Their sounds, grooves and other controls stay the same. The 808 is still identical to Init. After building, open `build/audition/kits/index.html` to switch between neutral and edited versions on the same beat.

## Six sound sources

[**Hear the six DRMS instruments kits · MP3, 28 seconds**](assets/drms-originals.mp3?raw=true)

Dead Room (0:00), Loose Change (0:05), Palm Reader (0:09), Night Ferry (0:14), Glass House (0:20) and Tin Spring (0:24). Each groove plays twice, with levels matched for comparison. This recording and the opening demo use the kits before the 0.9 edits.

Version 0.5 added 42 sounds across all 19 categories. Try **Dead Room** for a muffled snare and a picked bass, or **Night Ferry** for a minor chord over a spring and a hiss. [Try all six kits](INSTALL.md#try-the-new-instruments) or search for **DRMS instruments** in the listening desk.

| Source | Try | What to listen for |
|---|---|---|
| Membrane | Tea Towel | Cloth shortens the drum ring while the wires still buzz. |
| Particles | Seed Pod | Throw opens up the space between individual impacts. |
| Metal | Bell & Bow | Position takes you from a clear ping to an edge wash. |
| Contact | Finger Snap | Cup changes the hollow knock behind the fingertip. |
| String | Palm Bass | The palm damps the upper harmonics before the low note. |
| Chord | Dub Chord | Voicing brings in a seventh, then a ninth, without taking a second drum slot. |

## Play the whole kit with three macros

On every factory kit, **M4, M5 and M6** move the first, second and third character knobs across all nine drums. On the 808, M6 changes kick Weight, snare Rattle and clap Crowd in one gesture. Each drum starts from its own setting. Return to centre to get the original groove back.

M1–M3 still control Decay Scale, Squash and Drive. [See how the macros work](INSTALL.md#kit-macros), including how to use an older saved patch.

## Play your first kit

DRMS 0.10.0 requires Tracker Community Edition. It passed the [desktop checks](REPORT.md). The third knob, Kit screen, sounds and Randomize Patch still need a hardware check.

1. [Build the install ZIP](#build-on-macos).
2. Back up your SD card. Follow the [installation guide](INSTALL.md) for your card’s `System` or `.system` folder.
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

From the repository root:

```sh
./dependencies.sh
make verify
open build/audition/index.html
```

| Output | Contents |
|:---|:---|
| `dist/DRMS-0.10.0.zip` | The plugin, 46 kits, 46 preview copies, installation guide and license |
| `build/audition/index.html` | Offline listening desk with kit search, a shortlist, pitch comparisons and control sweeps |
| `build/DRMS.psyn` | The plugin alone |

The build uses [Tracker CE at 24e7d40](https://github.com/polyend/tracker-ce/tree/24e7d401c815c6336936ddaae8dbd4f7a5e30388) and GNU Arm Embedded 10.3-2021.10. Run `make mutants` to check that the tests catch deliberate faults.

## Credits

DRMS builds on the Tracker macro oscillator port and the Mote verification tools. The sound sources use Plaits and stmlib by Émilie Gillet (Mutable Instruments). Polyend and Tracker CE contributors provide the firmware, SDK and patch definitions.

[MIT license](LICENSE) · [Upstream notice](third_party/mi/NOTICE.md) · [DSP changes](third_party/mi/PATCHES.md) · [Drum icons](assets/icons)
