---
title: DRMS Percussion Engine - Plan
type: feat
date: 2026-12-18
origin: docs/requirements.md
artifact_contract: ce-unified-plan/v1
product_contract_source: legacy-requirements
execution: code
---

# DRMS Percussion Engine - Plan

## Goal Capsule

- **Objective:** A Tracker+ or Tracker Mini owner can load one synth instrument, DRMS, and play a nine-sound drum kit from a pattern. Each sound is picked from a catalogue of 100 and shaped with two character knobs. Shared Drive, Squash and decay controls shape the whole kit.
- **Means:** A `.psyn` plugin with one firmware voice that owns nine kit slots and a pool of four sound engines built on the Plaits DSP (KTD1, KTD2, KTD3).
- **Authority:** `docs/requirements.md` decides product behaviour. This plan decides how it is built. Where they disagree on behaviour, the requirements win, except the three changes listed under Product Contract preservation.
- **Execution profile:** One delivery, twelve units in dependency order. The repository has no remote, so the work ends as commits on a local branch. No pull request is opened.
- **Stop conditions:**
  - The CPU gate in U6 fails and restricting heavy models (R27) does not bring it under the limit.
  - The firmware loader checks reject the binary for a reason that cannot be fixed inside the plugin.
  - A change would require modifying the Tracker firmware.
- **Who finishes:** The implementing agent completes every unit. Shawn then listens to the audition gallery, approves or rejects sounds, and runs the on-device checklist. Both are outside this plan's Definition of Done.

---

## Product Contract

### Summary

DRMS is a percussion synth engine for Polyend Tracker CE, packaged as `DRMS.psyn`. One instrument holds a kit of nine slots. Each slot plays a Sound, which is a fixed recipe with two character knobs, plus Tune, Attack, Decay, Level, Pan, Filter and a choke target. A master tile adds Decay Scale, Drive, Squash and Volume, with a Drive amount and a Squash amount for each slot.

The catalogue ships with 100 candidate sounds, an 808 default kit, four more factory kits, an audition gallery for choosing sounds by ear, and an icon for every sound type.

### Problem Frame

The macro synth at `~/projects/tracker-macro-osc` exposes 24 Plaits models as one melodic voice. Its percussive sounds exist only in small corners of each model's parameter space, and one instrument plays one sound. Building a kit takes several instruments and several of the Tracker's eight shared synth voices. The factory PERC engine is a kit, but it offers six fixed analogue-style drums.

### Product Contract preservation

Changed against `docs/requirements.md`: R6, R25 and R26.

- R6: the origin says changing Sound relabels the two knobs. The firmware does not redraw parameter names until the tile is left and re-entered (KTD6), so the names stay fixed and the sound's own axis name appears in the value text.
- R25: the origin says catalogue rows are append-only. That rule now starts at the first device release, so the list can be ordered by family and pruned by ear before then.
- R26: the origin makes Shawn's listening sessions decide what ships. This plan delivers 100 candidates and the gallery; the listening is his.

### Key Decisions

- **A slot is a tweakable preset, not a mini-synth.** (session-settled: user-directed — chosen over four independent synth voices: two knobs with a distinct job per sound make dozens of usable sounds.) Governs R5, R6, R24.
- **Nine slots with a pool of four engines.** (session-settled: user-directed — chosen over a master filter in the last free row and over nine always-on engines: an extra drum is worth more, and four engines bound the CPU cost.) Governs R1, R13.
- **Notes follow the PERC engine's keys.** (session-settled: user-directed — chosen over cycling the four notes C to D#: the kit lands where PERC users expect it.) Governs R2, R3, R4.
- **Pitch comes from Tune.** (session-settled: user-directed — chosen over the played note setting pitch: the note is free to pick the slot.) Governs R2, R7.
- **Each slot names the slot it chokes.** (session-settled: user-directed — chosen over a few preset choke groups: any pair can be set.) Governs R10.
- **Drive and Squash each have an amount per slot.** (session-settled: user-directed — chosen over one amount for the whole kit: a slot can stay clean.) Governs R16, R17, R18.
- **Squash is one knob and it is harsh at the top.** (session-settled: user-approved — chosen over a separate mix knob: one control is enough.) Governs R17.
- **The Drive knob changes character, not only amount.** (session-settled: user-approved — chosen over one fixed distortion: tape, overdrive and fuzz on one control.) Governs R16.
- **Each slot has a one-knob DJ filter.** (session-settled: user-directed — chosen over a three-band EQ: one row per slot.) Governs R9.
- **No Velocity tile.** (session-settled: user-directed — chosen over two slots sharing a tile: the sequencer sets velocity per step.) Governs R20, R21.
- **Tune, Attack and Decay share one pattern, with ranges set per sound.** (session-settled: user-directed — chosen over one fixed range for every sound: each range ends where that sound stops being good.) Governs R7, R8.
- **Drum-model sounds use the model's own decay.** (session-settled: user-directed — chosen over an amp envelope on top of the model: one decay per sound.) Governs R8.
- **Name DRMS, 100 sounds, 808 default kit.** (session-settled: user-directed — chosen over a smaller first catalogue.) Governs R22, R24, R28.

### Requirements

**Notes and slots**

- R1. One instrument holds nine slots. Each slot plays one Sound.
- R2. MIDI notes 60, 62, 64, 65, 67, 69, 71 and 72 play slots 1 to 8 at a fixed pitch.
- R3. MIDI notes 61, 63, 66, 68 and 70 play the slot of the white key below.
- R4. MIDI notes 0 to 59 and 73 to 127 play slot 9, pitched by the note. Note 60 is the sound's home pitch.
- R5. Each slot has ten controls: Sound, Knob A, Knob B, Tune, Attack, Decay, Level, Pan, Filter, Chokes.

**Slot controls**

- R6. Knob A and Knob B each move a character axis defined by the slot's Sound. The parameter names are fixed. The value text carries the sound's own axis name, for example `Punch 40 %`.
- R7. Tune 0 is the sound's home pitch and the range is set per sound. On slots 1 to 8 Tune is the pitch. On slot 9 it offsets the played note.
- R8. Attack 0 is instant. Decay 50 % is the length the sound was designed with. Both ranges are set per sound. A drum-model sound's Decay drives the model's own decay; any other sound's Decay drives an amp-envelope decay.
- R9. Filter is bypassed at the centre. Turning left closes a low-pass and turning right opens a high-pass, with a fixed mild resonance.
- R10. Chokes is None or a slot. A hit on the slot silences the target slot.
- R11. A repeated hit on a fixed slot retriggers that slot. Slot 9 is polyphonic: each note sounds on its own engine.
- R12. Every sound is a one-shot. Note-offs are ignored.

**Voices**

- R13. At most four hits sound at once. When all four engines are busy, a new hit takes the quietest one, with a fade short enough not to click.
- R14. A whole kit uses one of the Tracker's eight synth voices.

**Master**

- R15. Decay Scale multiplies every slot's decay. At its default the decays are unchanged.
- R16. Drive at 0 is bypassed. Turning it up moves from tape-style rounding through overdrive to fuzz, at roughly even loudness. Each slot's Drive amount sets how much of the effect that slot gets.
- R17. Squash at 0 is bypassed. Turning it up moves from glue through pumping to a crushed, clipped sound.
- R18. Squash measures the whole kit, including slots whose Squash amount is 0. Each slot's amount blends that slot between its clean and squashed signal.
- R19. The signal order is sound, slot envelope, Drive, Filter, Squash, Volume.
- R20. A hit's level follows the note's velocity, whatever the Velocity macro is set to.

**Editor**

- R21. The Patch Editor shows ten section tiles and macro tiles M1 to M6. One section is named `Voice`, holds the master controls and receives the firmware's Voice Sleep row.
- R22. The engine's code name, display name, patch folder and file name are `DRMS`. No UI string, plugin name or folder name contains "Mutable Instruments" or "Plaits".
- R23. Parameter ids never change once released. New parameters are appended.

**Catalogue**

- R24. The catalogue holds 100 sounds across kicks, snares, claps, rims, hats, cymbals, rides, toms, tuned drums, bells, cowbells, plucks, clicks, zaps, shakers, textures, vocal hits and stabs. The Sound menu names sounds, not models.
- R25. Catalogue order is fixed from the first device release. After that, sounds are only appended.
- R26. For every sound, each knob changes the sound audibly across its whole range, and the two knobs change different measurable features.
- R27. No kit can exceed the CPU limit in KTD10. A model too heavy to allow four at once is kept out of the catalogue or limited.
- R28. The default patch is the 808 kit: Kick, Snare, Closed Hat, Open Hat, Clap, Cowbell, Cymbal, Rim Shot, Tom. The closed and open hats choke each other. Drive and Squash are off.
- R29. Four more factory kits ship as patches.

**Tools and release**

- R30. An audition gallery plays every sound with sweeps of Knob A, Knob B, Decay and Tune, on one HTML page.
- R31. Every sound type has an icon. The icons ship as SVG masters and 1-bit bitmaps, and the gallery and documents use them.
- R32. `make release` produces a zip laid out as the SD-card root, with `DRMS.psyn`, the factory patches and an install guide.
- R33. The released binary passes the loader, emulator and patch checks that Mote's tooling runs.

### Acceptance Examples

- AE1. Covers R13, R11. Given four toms ringing on slot 9, when the kick is hit, then the quietest tom fades out and the kick sounds at full level.
- AE2. Covers R10. Given the open hat ringing and the closed hat set to choke it, when the closed hat is hit, then the open hat is silent within 3 ms.
- AE3. Covers R10. Given slots A and B set to choke each other, when A then B arrive on one step, then only B sounds.
- AE4. Covers R18. Given the kick's Squash amount at 0 and the hat's at 100 %, when both play with Squash at 70 %, then the kick's part of the output equals its dry signal and the hat's level dips while the kick sounds.
- AE5. Covers R2, R3, R4. Given the default kit, then notes 59, 60, 61, 72 and 73 play slots 9, 1, 1, 8 and 9.
- AE6. Covers R12. Given a kick held on one track, when a hat on another track is released, then no second kick sounds.
- AE7. Covers R20. Given the default patch, when the same slot is hit at velocity 127 and at velocity 40, then the second hit is quieter by the velocity curve in KTD9.

### Scope Boundaries

Non-goals:

- LFOs, modulation envelopes and a mod matrix. Macros and the sequencer cover movement.
- Pitch bend. Every sound is a one-shot.
- A master filter. The row went to the ninth slot.
- Firmware changes of any kind.

Considered and not built:

- **A final output limiter.** Drive is level-compensated and Squash ends in its own clipper, so the clean path would pay for a stage it does not need. Evidence that would change this: a factory kit measuring above full scale in the patch audition check (U11).
- **Dynamic parameter names for the knobs.** See KTD6. Evidence that would change this: the device redrawing names on a Sound change.
- **A fifth engine to crossfade steals.** The steal fade is short and the hit waits for it (KTD4). Evidence that would change this: an audible gap in the gallery's dense-pattern demo.

#### Deferred to Follow-Up Work

- Shawn's listening sessions over the gallery, and the catalogue edits that follow.
- The on-device checklist in `REPORT.md`, including which octave name the pattern view shows for note 60.
- Freezing the catalogue order and the golden parameter table at the first device release.
- On-device icons, which need a firmware change (R31 covers the asset set only).

### Open Questions

None block the work. Two calls were made without Shawn and are recorded under Assumptions: the default macro targets and the four extra kits.

### Sources

- `docs/requirements.md`: the brainstorm's decisions and the voice-routing spike result.
- `spike/voice_routing/run.sh`: the firmware's own `InstrumentImpl.cpp` driven with a one-voice instrument.
- `~/projects/tracker-macro-osc` (machine-local): the Plaits port DRMS forks. `engines/macro_osc.cpp`, `third_party/mi/` with `PATCHES.md` and `NOTICE.md`, `host-test/host_test.cpp`.
- `~/projects/Tracker` (machine-local): Mote's build and verification tooling. `dependencies.sh`, `Makefile`, `tools/psyn_emu.py`, `tools/psyn_check.py`, `tools/patch_codec.py`, `tools/make_patches.py`, `tools/check_patches.py`, `tools/mutants.py`, `tools/make_release.py`, `tools/test_release.py`, `host/test_util.h`.
- Firmware source, tracker-ce at `24e7d401c815c6336936ddaae8dbd4f7a5e30388`: `synth/source/instrument/InstrumentImpl.cpp`, `synth/source/synths/PsynLoader.cpp`, `core/interface/instrumentEditor/SynthPatchEditor.cpp`, `synth/source/patch/PatchImpl.cpp`, `synth-plugin-sdk/`.

---

## Planning Contract

### Key Technical Decisions

- KTD1. **One firmware voice, notes read from the MIDI event.** The plugin is packed with `--max-voices 1 --default-voices 1`. The voice class overrides `onMidiEvent` and never fills the SDK's held-note stack, because that stack re-fires a held note when the note above it is released (spike: 28 note-ons became 36 calls). Serves R12, R14.
- KTD2. **Three kinds of sound source behind one interface.** A source is struck with pitch, velocity and recipe values, renders 12-sample blocks, and reports when it is silent.
  - *Drum source:* calls the Plaits drum classes (`AnalogBassDrum`, `SyntheticBassDrum`, `AnalogSnareDrum`, `SyntheticSnareDrum`, the two `HiHat` variants) directly. Through `plaits::Voice` each drum engine renders both of its models every block, delays the trigger by 5 blocks and ties parameters together. Direct calls cost about half and give every parameter its own input.
  - *Voice source:* wraps `plaits::Voice` for every other model, reusing the macro synth's trigger re-arm, level and LPG wiring.
  - *Generator source:* two small new generators, a multi-burst noise clap and a two-square cowbell, built from `stmlib::Svf` and `stmlib::Random`. Plaits has neither.
  - This was close to a bake-off. It did not need one: both research passes found the same costs in the source, and the choice sits behind one interface, so reversing it later does not touch stored data.
- KTD3. **A pool of four engines, each able to act as any source kind.** Each engine owns one `plaits::Voice` with its own 16 KB engine RAM, the drum-class states and the two generators. The estimate is about 30 KB per engine and 120 KB for the pool, against a 1,920 KB arena. U6 measures the real figure.
- KTD4. **Allocation rules.**
  - A fixed slot keeps a weak link to its engine. The link breaks when the engine is stolen.
  - A slot 9 note retriggers the engine already playing that note, otherwise it takes a new engine.
  - A free engine that already holds the wanted model is preferred, which avoids a model reset.
  - With no free engine, the quietest is stolen. Loudness is a smoothed output peak. An engine struck less than 20 ms ago counts as loud, so two hits on one step do not steal each other.
  - A stolen or choked engine fades over 2 ms, in 12-sample blocks. The new hit starts on that engine when the fade ends. A second hit arriving for the same engine during the fade replaces the first.
  - Hits are handled in arrival order. A hit chokes its target before it starts. A slot cannot choke itself. A choked slot does not pass the choke on.
- KTD5. **Stored values are normalised; the recipe maps them at the strike.** Tune is stored as -1 to +1, Attack and Decay as 0 to 1, with the same minimum, maximum and default for every sound. Nothing in the firmware re-clamps a stored value when Sound changes, so the stored range cannot depend on the sound. The formatter reads the slot's Sound and shows semitones, milliseconds and percent. Serves R7, R8.
- KTD6. **Fixed parameter names; the value text names the axis.** The firmware re-runs `createMetadata` when a parameter flagged `invalidatesOtherMetadata` changes, but the editor redraws with `refreshList=false`, so names stay stale until the tile is re-entered (`SynthPatchEditor.cpp`, `changeSynthPatchParamValue`). A wrong label is worse than a generic one. Formatters receive the patch and read the slot's Sound each time they run, so the row being turned always shows the right axis. No parameter sets `invalidatesOtherMetadata`, which also avoids rebuilding metadata with audio interrupts off on every Sound edit. Serves R6.
- KTD7. **Latched and live parameters.** Sound, Tune, Attack, Decay, Decay Scale and Chokes are read at the strike. Knob A, Knob B, Level, Pan, Filter and the Drive and Squash amounts are read every block and smoothed over about 5 ms. A Sound change or a patch load does not cut a ringing tail.
- KTD8. **Squash is one kit-level gain with a dry bus and a wet bus.**
  - The detector reads the sum of every slot after its filter.
  - It produces one gain per sample. Each slot sends `(1 - amount)` of its signal to the dry bus and `amount` times the gain to the wet bus.
  - Makeup gain and the hard clipper act on the wet bus only. The output is dry plus wet.
  - With an amount of exactly 0 the wet send is skipped, not multiplied by zero, so a slot at 0 % is bit-identical to its Squash input even if the wet bus overflows.
  - With the Squash knob at 0 the whole stage is skipped.
  - Serves R17, R18.
- KTD9. **Velocity and levels.**
  - Hit gain is `(velocity / 127)` squared, floored at -30 dB.
  - A note-on with velocity 0 is ignored. A note above 127 is ignored.
  - The Velocity macro has no default target, or velocity would apply twice.
  - Pan is constant-power.
  - The kit is mixed with 6 dB of headroom at the default Volume.
- KTD10. **CPU gate: the worst block, not the mean.** The emulator counts instructions per 128-sample block. The gate is the largest single block in the worst-case scene, including the block where engines reset for a new model. It must stay under 60 % of the 1,741,497-cycle block budget at 2 cycles per instruction. This is Mote's criterion applied to the maximum, because an average over 8 blocks hides the reset spike. Serves R27.
- KTD11. **Sleep.** The voice is active while any engine sounds, any fade or queued hit is pending, or the Squash gain has not returned to unity. The test uses the signal before Squash makeup gain, or high Squash settings would keep the voice awake on noise. On going idle the filter and detector states are cleared. With Voice Sleep off, an idle voice writes zeros and skips the pool.
- KTD12. **Pins and tooling.** tracker-ce is pinned at `24e7d401c815c6336936ddaae8dbd4f7a5e30388`, the commit Mote's emulator and checks were transcribed from, and the toolchain is GNU Arm Embedded 10.3-2021.10. `dependencies.sh` fetches and verifies both. The patched Plaits and stmlib sources are copied into `third_party/mi/` with their `NOTICE.md` and `PATCHES.md`, because the patches are local.
- KTD13. **Engine core in headers, glue in one file.** The kit, pool, sources, catalogue and effects live in `src/*.h` with no SDK dependency, tested natively under AddressSanitizer. `src/drms.cpp` is the SDK glue: parameters, metadata, MIDI and render. This is Mote's layout. The macro synth's single-file layout can only be tested through the plugin ABI.
- KTD14. **Type id 701** for both id fields, fixed, as the macro synth does with 700. A fixed id keeps OXIDE's id stable when a plugin sorts before it.
- KTD15. **Section names are `Slot 1` to `Slot 9` and `Voice`.** They get the gear icon and their own label. A drum word in a section name would pick a firmware drum icon but replace the label with that word, so two kicks would both read "Kick". Note names stay out of section names because the Tracker+ shows them one octave up.

### High-Level Technical Design

Signal path for one block:

```mermaid
flowchart TB
  N[note-on] --> M[note map: 128 entries]
  M --> A[allocate engine: reuse, free, or steal quietest]
  A --> E1[engine 1..4: drum / voice / generator source]
  E1 --> ENV[slot envelope and hit gain]
  ENV --> D[Drive: slot amount]
  D --> F[Filter: LP / off / HP]
  F --> DET[kit sum to Squash detector]
  F --> DRY[dry bus: 1 - amount]
  DET --> G[one gain per sample]
  G --> WET[wet bus: amount x gain, makeup, clipper]
  F --> WET
  DRY --> OUT[sum, pan already applied, Volume]
  WET --> OUT
```

Engine states:

```mermaid
stateDiagram-v2
  [*] --> Idle
  Idle --> Sounding: strike
  Sounding --> Sounding: retrigger, same slot or same slot-9 note
  Sounding --> Fading: stolen or choked
  Fading --> Sounding: queued hit starts
  Fading --> Idle: no queued hit
  Sounding --> Idle: source reports silence
```

### Output Structure

```text
src/
  drms.cpp              SDK glue: params, metadata, MIDI, render
  drms_kit.h            note map, pool, allocation, choke, slot state
  drms_source.h         source interface, drum / voice / generator sources
  drms_gen.h            clap and cowbell generators
  drms_fx.h             Drive, Filter, Squash, pan and mix
  drms_sounds.h         recipe type and the catalogue table
  drms_params.h         parameter ids and layout
host/
  test_util.h           copied from Mote
  test_kit.cpp  test_sources.cpp  test_fx.cpp  test_sounds.cpp  test_abi.cpp
  render_sound.cpp      native renderer the gallery drives
tools/
  psyn_emu.py  psyn_check.py  patch_codec.py  make_patches.py  check_patches.py
  drms_params.py        golden parameter table
  audition.py           gallery builder
  make_icons.py         icon exporter
  mutants.py  make_release.py  test_release.py  test_dependencies.sh  sdk_flags.mk
assets/icons/           SVG masters and 1-bit bitmaps
patches/                factory kit definitions
third_party/mi/         patched Plaits and stmlib, NOTICE.md, PATCHES.md
dependencies.sh  Makefile  VERSION  LICENSE  README.md  INSTALL.md  REPORT.md
```

### Assumptions

- Default macros: M1 Decay Scale, M2 Squash, M3 Drive, M4 slot 1 Knob A, M5 slot 2 Knob A, M6 slot 3 Filter. No macro targets Sound or Chokes.
- The four extra factory kits are a 909 kit, a 606-style kit, a metal kit and a texture kit.
- Each slot's Drive amount and Squash amount default to 100 %, so the master knobs work alone on a fresh patch.
- Decay Scale runs from 0.25x to 4x on an exponential curve, with 1x at the centre.
- The Filter's bypass zone is 47 % to 53 %. The low-pass bottoms out near 100 Hz and the high-pass tops out near 8 kHz.
- Init Patch restores the 808 kit, because the default kit is the parameter defaults. Shift + Init Patch randomises Knob A and Knob B on each slot and nothing else.
- The catalogue's 100 sounds are candidates judged by measurement. None has been heard.
- The first version is 0.1.0.

### Risks

| Risk | Handling |
|---|---|
| Four heavy models at once exceed the CPU gate | U6 measures before the catalogue is written. R27 allows limiting a model. |
| `psyn_check.py` rejects math functions Plaits links and Mote does not | U1 finds this on the first build. An allow-list is added only for functions the macro synth's shipped binary also links. |
| The emulator's instruction count understates real cycles | The gate uses 2 cycles per instruction and 60 % of budget. The device checklist includes a four-voice pattern. |
| A drum class keeps state between strikes when called directly | The drum source re-initialises the class at each strike. U2 tests two strikes for identical output. |
| Knob distinctness passes on numbers but sounds alike | The gallery exists for this. The plan does not claim any sound is good. |

---

## Implementation Units

| Unit | Title | Key files | Depends on |
|---|---|---|---|
| U1 | Scaffold, pins and a loadable empty engine | `dependencies.sh`, `Makefile`, `src/drms.cpp`, `tools/psyn_check.py`, `tools/psyn_emu.py` | none |
| U2 | Sound sources | `src/drms_source.h`, `src/drms_gen.h`, `host/test_sources.cpp` | U1 |
| U3 | Kit core | `src/drms_kit.h`, `host/test_kit.cpp` | U2 |
| U4 | Effects and mix | `src/drms_fx.h`, `host/test_fx.cpp` | U3 |
| U5 | Plugin glue and metadata | `src/drms.cpp`, `src/drms_params.h`, `tools/drms_params.py`, `host/test_abi.cpp` | U4 |
| U6 | CPU and memory gate | `tools/psyn_emu.py`, `REPORT.md` | U5 |
| U7 | Catalogue framework, 808 kit and the distinctness test | `src/drms_sounds.h`, `host/test_sounds.cpp` | U6 |
| U8 | Catalogue to 100 sounds | `src/drms_sounds.h` | U7 |
| U9 | Icons | `assets/icons/`, `tools/make_icons.py` | U7 |
| U10 | Audition gallery | `tools/audition.py`, `host/render_sound.cpp` | U8, U9 |
| U11 | Factory patches | `patches/`, `tools/make_patches.py`, `tools/check_patches.py` | U8 |
| U12 | Release, documents and mutants | `tools/make_release.py`, `tools/mutants.py`, `INSTALL.md`, `README.md`, `REPORT.md` | U10, U11 |

### U1. Scaffold, pins and a loadable empty engine

- **Goal:** `./dependencies.sh && make` builds a `DRMS.psyn` that the loader checks accept and that renders silence from one voice.
- **Requirements:** R14, R22, R33.
- **Dependencies:** none.
- **Files:** `dependencies.sh`, `Makefile`, `VERSION`, `LICENSE`, `.gitignore`, `src/drms.cpp`, `third_party/mi/` (copied), `tools/sdk_flags.mk`, `tools/psyn_check.py`, `tools/psyn_emu.py`, `tools/test_dependencies.sh`, `host/test_util.h`, `spike/voice_routing/run.sh`.
- **Approach:**
  1. Copy `dependencies.sh` and its test from Mote. Keep the tracker-ce and toolchain pins (KTD12). Drop the Beads and stmlib fetches.
  2. Copy `third_party/mi/` from the macro synth unchanged, with `NOTICE.md` and `PATCHES.md`.
  3. Write the Makefile on Mote's pattern: flags read from the SDK's own Makefile through `sdk_flags.mk`, plus the Plaits defines `PLAITS_SAMPLE_RATE=44100.0f` and `PLAITS_SAMPLE_RATE_IS_EXACT`.
  4. Write a minimal voice per KTD1 with a `Voice` section and one Volume parameter.
  5. Copy `psyn_check.py` and the generic parts of `psyn_emu.py`. Remove `run_mote`.
  6. Point the spike's default firmware path at `third_party/tracker-ce` and re-run it.
- **Execution note:** This is packaging. Prove it by loading the binary in the emulator, not by unit tests.
- **Patterns to follow:** Mote's `Makefile` and `dependencies.sh`; the macro synth's `PLAITS_DEFS`, link order and `--wrap=malloc` flags.
- **Test scenarios:**
  - The built header reads code name `DRMS`, type id 701, default and maximum voices 1, two output channels.
  - `psyn_check.py` passes against the SDK's OXIDE reference built with the same toolchain.
  - The emulator loads the file, creates one voice and renders 10 blocks of exact zeros.
  - The emulator's self-test rejects a corrupted header and a bad relocation.
  - The voice-routing spike passes against the pinned firmware.
  - `tools/test_dependencies.sh` passes.
- **Verification:** `make` and `make check` exit 0 from a clean checkout after `./dependencies.sh`.

### U2. Sound sources

- **Goal:** Any recipe can be struck and rendered through one interface, with the three source kinds of KTD2.
- **Requirements:** R8, R24.
- **Dependencies:** U1.
- **Files:** `src/drms_source.h`, `src/drms_gen.h`, `src/drms_sounds.h` (recipe type and six test recipes), `host/test_sources.cpp`.
- **Approach:**
  1. Define the recipe: source kind, model, base values, knob curves, Tune, Attack and Decay maps, what Decay drives, sound type, names.
  2. Drum source: re-initialise the class at each strike and feed decay from the recipe's Decay map.
  3. Voice source: one `plaits::Voice`, 12-sample blocks, trigger re-arm and silence detection taken from `macro_osc.cpp` (`renderPlaitsBlock`, `levelForLpg`, the sleep predicates).
  4. Clap: three or four noise bursts about 10 ms apart, then a tail, through a band-pass.
  5. Cowbell: two squares near 540 Hz and 800 Hz through a band-pass, with a two-stage decay.
- **Patterns to follow:** `macro_osc.cpp` for the `plaits::Voice` embedding; `plaits/dsp/drums/hi_hat.h` for the two-stage envelope.
- **Test scenarios:**
  - Each of the six test recipes renders finite, audible output and then reports silence.
  - Two strikes of the same drum recipe 2 s apart give identical output.
  - A drum recipe's Decay at 20 % rings for less time than at 80 %.
  - A voice-source recipe struck twice 30 samples apart produces two attacks.
  - Tuning: a tom recipe at Tune +12 semitones measures one octave above Tune 0, within 20 cents.
  - The clap's envelope shows at least three peaks in the first 40 ms.
  - The cowbell's spectrum has its two strongest partials within 3 % of the two square frequencies.
  - Edge: velocity at the floor still produces output above -60 dB.
- **Verification:** `make test` passes under AddressSanitizer and UBSan.

### U3. Kit core

- **Goal:** Notes become hits on the right slots, with the allocation, choke and latch rules of KTD4 and KTD7.
- **Requirements:** R1, R2, R3, R4, R10, R11, R12, R13, R20. Session-settled decisions arrive through these R-IDs.
- **Dependencies:** U2.
- **Files:** `src/drms_kit.h`, `host/test_kit.cpp`.
- **Approach:** One 128-entry note table; four engines; per-slot latched and live state; hit gain per KTD9; the engine state machine in the diagram above.
- **Execution note:** Write the note-map and allocation tests first. They are the contract.
- **Test scenarios:**
  - Covers AE5. All 128 notes map to the slot the table in R2 to R4 gives.
  - Covers AE1. Four slot-9 notes then a kick: the quietest tom fades, the kick sounds at full level.
  - Five slot-9 notes: four engines sound and the first-struck quietest is gone.
  - A kick whose engine was stolen is hit again: it takes an engine and sounds.
  - Covers AE2. Closed hat chokes a ringing open hat: the open hat is below -60 dB within 3 ms.
  - Covers AE3. A and B choke each other, A then B on one step: only B sounds. B then A: only A sounds.
  - A slot set to choke itself retriggers normally.
  - A chokes B and B chokes C: hitting A leaves C ringing.
  - Choke target slot 9 silences every slot-9 engine.
  - Two hits on one step with a full pool: the second does not steal the first.
  - A hit arriving during a steal fade starts when the fade ends; a second one replaces it.
  - Covers AE6. Note-offs in any order produce no hit.
  - Velocity 0 and note 200 produce no hit, no choke and no steal.
  - Covers AE7. Velocity 127 and 40 differ by the KTD9 curve.
  - Sound changed on a ringing slot: the tail continues unchanged and the next hit uses the new sound.
  - Decay Scale changed on a ringing slot: the tail is unchanged.
  - The same slot-9 note twice retriggers one engine.
  - A free engine holding the wanted model is chosen over another free engine.
- **Verification:** `make test` passes; every scenario above has a named check.

### U4. Effects and mix

- **Goal:** Drive, Filter, Squash, pan and Volume behave as R9 and R15 to R19 state.
- **Requirements:** R9, R15, R16, R17, R18, R19.
- **Dependencies:** U3.
- **Files:** `src/drms_fx.h`, `src/drms_kit.h`, `host/test_fx.cpp`.
- **Approach:** Drive is three shapers crossfaded around 33 % and 66 %, with a measured gain table for loudness. Filter is one state-variable filter per slot. Squash follows KTD8. Sleep follows KTD11.
- **Test scenarios:**
  - Drive 0 is bit-identical to bypass. A slot Drive amount of 0 is bit-identical to bypass at any Drive setting.
  - Drive at 10 %, 30 %, 50 %, 70 % and 95 % holds output RMS within 3 dB of the input on a reference kick and hat.
  - Drive at 20 %, 50 % and 90 % gives three different harmonic profiles (odd-to-even ratio and total distortion rise in that order).
  - Turning Drive through 33 % and 66 % produces no level step above 1 dB.
  - Filter at 50 % is bit-identical to bypass. At 10 % a 5 kHz tone is down at least 24 dB. At 90 % a 100 Hz tone is down at least 24 dB.
  - Sweeping Filter across the bypass zone produces no step above 1 dB at either edge.
  - Squash 0 is bit-identical to bypass with any slot amounts.
  - Covers AE4. Kick at amount 0, hat at 100 %, Squash 70 %: the kick-only render equals its dry signal bit for bit, and the hat's level drops by at least 6 dB while the kick sounds.
  - Every slot at amount 0 with Squash at 100 % equals Squash 0 bit for bit.
  - Squash at 100 % never outputs above the clipper ceiling and never outputs a non-finite sample.
  - Squash gain reduction rises with the knob at 20 %, 50 %, 80 % and 100 %.
  - Pan hard left gives silence on the right channel.
  - The voice reports idle within 0.5 s of the last tail at Squash 0 and at Squash 100 %.
  - After idle and wake, a hit renders the same as the first hit after reset.
  - A storm of 112 parameter changes followed by a render produces finite output.
- **Verification:** `make test` passes.

### U5. Plugin glue and metadata

- **Goal:** The plugin exposes the 112 parameters in ten sections and drives the kit core from the firmware's calls.
- **Requirements:** R5, R6, R7, R8, R14, R20, R21, R22, R23.
- **Dependencies:** U4.
- **Files:** `src/drms.cpp`, `src/drms_params.h`, `tools/drms_params.py`, `tools/psyn_emu.py`, `host/test_abi.cpp`.
- **Approach:**
  1. Generate the nine slots' parameters with the `integer_sequence` technique from `macro_osc.cpp` (`addLfoParams`).
  2. Sections per KTD15. Formatters per KTD5 and KTD6.
  3. Default macros and the empty Velocity macro per Assumptions and KTD9.
  4. Randomizer per Assumptions.
  5. A golden table of id, name, minimum, maximum and default in `tools/drms_params.py`, checked by the emulator.
- **Patterns to follow:** `macro_osc.cpp` `createMetadata` and `initDefaultMacros`; Mote's `tools/mote_params.py` and `check_metadata`; the macro synth's `host_test.cpp` fake host API.
- **Test scenarios:**
  - Metadata lists 112 parameters, ten sections of at most 30 rows, a section named exactly `Voice` with at most 29 rows, and matches the golden table row for row.
  - The emulator's tile replay shows ten section tiles then M1 to M6, sixteen tiles in all.
  - Every parameter name, section name and formatted value fits in 23 characters, for every sound in the catalogue.
  - Knob A's value text for the 808 kick starts with that sound's axis name; after Sound changes it starts with the new sound's axis name.
  - Tune's value text reads in semitones using the slot's sound's range.
  - Through the plugin ABI: a note-on at 60 renders audio; note 60 then 64 on one step renders both; a note-off renders nothing new.
  - Velocity reaches the hit level with the Velocity macro empty.
  - The randomizer changes only Knob A and Knob B values and stays within their ranges.
  - Init values reproduce the 808 kit table in R28, including the two hat chokes.
  - No UI string contains "Plaits" or "Mutable".
  - A patch written with one fewer parameter loads with the last parameter at its default (the emulator's `firmware_deserialize`).
- **Verification:** `make test` and `make check` pass.

### U6. CPU and memory gate

- **Goal:** The worst case is measured in the emulator against KTD10, and the result decides which models the catalogue may use.
- **Requirements:** R13, R27.
- **Dependencies:** U5.
- **Files:** `tools/psyn_emu.py`, `src/drms_sounds.h`, `REPORT.md`.
- **Approach:**
  1. Add a per-block maximum to the emulator's instruction count.
  2. Measure each model alone, then the worst four together with Drive, Filter and Squash on, struck on one block so four model resets coincide.
  3. Record arena use after metadata and one voice.
  4. If the gate fails, give each of the heaviest models a `max_concurrent` value of 1 or 2 in its recipe, or remove it. The U3 allocator enforces the value: when a limited model already holds that many engines, a new hit of that model steals the quietest engine playing that model instead of taking another engine. This covers user-built kits and slot 9, not only factory kits. Re-measure the worst-case scene with the caps in force.
- **Test scenarios:**
  - The emulator prints instructions per block as mean and maximum for every model and for the worst-case scene.
  - The check fails when the gate threshold is set below the measured maximum (the gate can fail).
  - The worst-case scene's maximum block is under the KTD10 limit.
  - Arena use is under 25 % of 1,920 KB.
  - Stack high-water stays under 8,192 bytes.
- **Verification:** `make check` passes and `REPORT.md` carries the table.

### U7. Catalogue framework, 808 kit and the distinctness test

- **Goal:** The nine 808 sounds exist as real recipes, and a test enforces R26 on every recipe.
- **Requirements:** R24, R26, R27, R28.
- **Dependencies:** U6.
- **Files:** `src/drms_sounds.h`, `host/test_sounds.cpp`, `host/render_sound.cpp`.
- **Approach:**
  1. Write the nine 808 recipes first in the table, so their indexes are the parameter defaults.
  2. Measure five features per render: decay time, spectral centroid, noise ratio, pitch-drop depth, attack sharpness.
  3. For each knob, sweep five positions and record which features move by more than a threshold.
- **Execution note:** Prove the test can fail before trusting it: a recipe whose Knob B does nothing, and a recipe whose two knobs are the same curve.
- **Test scenarios:**
  - Each knob of each recipe moves at least one feature by more than the threshold between its ends.
  - Each knob's middle position differs from both ends.
  - The two knobs' strongest features differ, or the same feature moves in clearly different amounts alongside a second feature.
  - Every recipe at every corner of Knob A, Knob B, Tune and Decay renders finite output under full scale and reaches silence within its declared maximum length.
  - Decay 50 % with Decay Scale at 1x matches the recipe's designed length within 10 %.
  - A recipe with `max_concurrent` 1 struck on two slots sounds on one engine only; struck four times on slot 9 it holds one engine.
  - The dead-knob recipe and the twin-knob recipe each fail with a message naming the sound and the knob.
- **Verification:** `make test` passes; the two control recipes fail when switched in.

### U8. Catalogue to 100 sounds

- **Goal:** The table holds 100 candidate sounds that pass U7's test.
- **Requirements:** R24, R26, R27.
- **Dependencies:** U7.
- **Files:** `src/drms_sounds.h`.
- **Approach:** Add recipes family by family, in menu order after the 808 kit: kicks, snares and claps and rims, hats, cymbals and rides, toms and tuned drums, bells and cowbells, plucks, clicks and zaps, shakers and textures, vocal hits, stabs. Start from the model corners in the research notes. Keep a recipe only if it passes the test without loosening thresholds.
- **Test scenarios:**
  - The table has 100 rows with unique names of at most 23 characters.
  - Every family in R24 has at least three sounds.
  - Every row passes every U7 scenario.
  - No two rows render near-identical output at their default settings (feature distance above a threshold).
- **Verification:** `make test` passes with 100 rows.

### U9. Icons

- **Goal:** Every sound type has an icon in the repository, and every recipe names its type.
- **Requirements:** R31.
- **Dependencies:** U7.
- **Files:** `assets/icons/*.svg`, `assets/icons/png/*.png`, `assets/icons/index.html`, `tools/make_icons.py`.
- **Approach:** One SVG per type: single colour, square view box, strokes that survive a 32-pixel export. `make_icons.py` exports 1-bit PNGs at 32 and 64 pixels and writes a contact sheet.
- **Test scenarios:**
  - Every sound type used by a recipe has an SVG and both PNG sizes.
  - Every PNG contains only two pixel values and is not blank.
  - No two icons export to the same bitmap.
  - A recipe naming a type with no icon fails the check.
- **Verification:** `make icons` exits 0; the contact sheet shows every icon at both sizes.

### U10. Audition gallery

- **Goal:** `make audition` writes one HTML page where every sound can be heard across its knob ranges.
- **Requirements:** R30.
- **Dependencies:** U8, U9.
- **Files:** `tools/audition.py`, `host/render_sound.cpp`, `Makefile`.
- **Approach:** The native renderer writes one WAV per sound per sweep: Knob A, Knob B, Decay and Tune at five positions each, as a short phrase. The page groups sounds by family with the icon, the axis names and the measured features, and adds a dense-pattern demo for each factory kit.
- **Patterns to follow:** the macro synth's `MACRO_RENDER` mode and the index writer in its `tools/presets.py`.
- **Test scenarios:**
  - The page lists 100 sounds and every linked WAV and icon exists.
  - Every WAV is audible, finite and under full scale.
  - A sound missing from the output makes the build fail.
- **Verification:** `make audition` exits 0 and prints the absolute path of the page.

### U11. Factory patches

- **Goal:** Five kits ship as `.patch` files the firmware's own decoder accepts.
- **Requirements:** R28, R29, R33.
- **Dependencies:** U8.
- **Files:** `patches/kits.py`, `tools/patch_codec.py`, `tools/make_patches.py`, `tools/check_patches.py`, `host/patch_decode.c`.
- **Approach:** Copy the codec and checks from Mote. Kits are defined by parameter name, so the metadata from the real binary supplies ids and ranges.
- **Test scenarios:**
  - Each patch decodes with the firmware's nanopb decoder and loads in the emulator with every value in range.
  - The codec round-trips the firmware's own factory patches byte for byte.
  - Two deliberately broken patches are rejected (the check can fail).
  - Each kit plays a test pattern in the emulator: audible, finite, peak under full scale.
  - The 808 patch equals Init Patch value for value.
- **Verification:** `make check` passes.

### U12. Release, documents and mutants

- **Goal:** `make release` writes `dist/DRMS-0.1.0.zip`, and the documents say what was and was not verified.
- **Requirements:** R22, R32, R33.
- **Dependencies:** U10, U11.
- **Files:** `tools/make_release.py`, `tools/test_release.py`, `tools/mutants.py`, `INSTALL.md`, `README.md`, `REPORT.md`, `LICENSE`.
- **Approach:** Copy the release scripts from Mote and drop sample handling. `INSTALL.md` covers install, the key map, the tiles, the stale value text after a Sound change, and uninstall. `REPORT.md` covers sizes, the CPU table, what was verified on the desktop, and a five-minute device checklist. The checklist includes the Tune step size: the editor moves a parameter by 1/200 of its range per encoder step, so Tune may not land on exact semitones. `mutants.py` gets a new list covering the kit core, effects and metadata.
- **Test scenarios:**
  - The zip holds `System/Synths/DRMS.psyn`, `System/Synths/Patches/DRMS/` with five patches, and `INSTALL.md`.
  - The `.psyn` read back from the zip loads in the emulator.
  - `test_release.py` passes its failure scenarios and runs the install commands against mock SD cards.
  - At least 30 mutants are applied and every one is caught.
  - `README.md` and `LICENSE` credit Emilie Gillet and Polyend; the name rule in R22 holds for every shipped string.
- **Verification:** `make verify` exits 0 from a clean checkout; `make mutants` exits 0.

---

## Verification Contract

| Command | Proves | Units |
|---|---|---|
| `./dependencies.sh` | Pinned firmware source and toolchain are present and verified | U1 |
| `make` | `build/DRMS.psyn` builds with zero warnings in `src/` | all |
| `make test` | Native tests of sources, kit, effects, catalogue and the plugin ABI under AddressSanitizer and UBSan | U2 to U5, U7, U8 |
| `make check` | Static loader checks, emulator run, metadata golden table, CPU gate, patch checks | U1, U5, U6, U11 |
| `spike/voice_routing/run.sh` | Every note reaches the one voice in the firmware's own routing code | U1 |
| `make icons` | Icon set is complete and exported | U9 |
| `make audition` | Gallery builds with every sound | U10 |
| `make release` | Zip is built, read back and re-verified | U12 |
| `make verify` | All of the above except mutants | U12 |
| `make mutants` | The tests catch deliberate defects | U12 |

A check that passes without having been shown to fail is not evidence. U6, U7, U11 and U12 each carry a scenario that makes the check fail on purpose.

---

## Definition of Done

- `make verify` and `make mutants` exit 0 from a clean checkout after `./dependencies.sh`.
- Every requirement R1 to R33 is covered by a passing check named in its unit, or is listed in `REPORT.md` as needing the device.
- `REPORT.md` states section sizes, arena use, the CPU table with the worst block, every deviation from this plan, and the device checklist.
- `README.md` states that the engine has not run on a real Tracker and that no sound has been approved by ear.
- The catalogue has 100 rows. Any model limited by U6 is named in `REPORT.md`.
- No abandoned experiment, unused recipe or dead code path remains in the diff.
- Everything is committed on the work branch. Nothing is pushed.

| Unit | Done when |
|---|---|
| U1 | The empty engine passes the loader checks and the spike passes against the pinned firmware |
| U2 | Six test recipes pass the source tests |
| U3 | Every kit scenario has a passing named check |
| U4 | Every effects scenario passes, including the bit-exact bypasses |
| U5 | Metadata matches the golden table and the ABI test plays the default kit |
| U6 | The worst block is under the gate and the table is in `REPORT.md` |
| U7 | The 808 kit passes and both control recipes fail |
| U8 | 100 rows pass |
| U9 | Every sound type has an icon in three files |
| U10 | The gallery page builds with 100 sounds |
| U11 | Five patches pass the firmware decoder |
| U12 | The zip is verified and the mutants are caught |
