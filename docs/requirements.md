# DRMS: a percussion engine for Polyend Tracker CE (requirements)

Name **DRMS**: code name `DRMS`, display name `DRMS`, patch folder `DRMS`, file `DRMS.psyn`. Status: desktop candidate. See [verification and remaining device checks](../REPORT.md).

## What it is

A drum kit in one synth instrument. It has 9 slots. Each slot plays one **Sound** from a curated catalogue. Each sound is a fixed recipe built on the Plaits DSP, with two character knobs that do something distinct for that sound. A shared master section adds Drive, Squash (compression) and decay control on top.

It is built as a fork of `~/projects/tracker-macro-osc` (the Plaits port). It runs on Tracker+ and Tracker Mini with stock CE firmware only.

## Decisions

### Note map (follows the factory PERC engine)

| MIDI notes | PERC's name for them | Plays |
|---|---|---|
| 60, 62, 64, 65, 67, 69, 71, 72 | C4, D4, E4, F4, G4, A4, B4, C5 | Slots 1–8. Fixed pitch, set by Tune only. |
| 61, 63, 66, 68, 70 | C#4, D#4, F#4, G#4, A#4 | The slot of the white key below. |
| 0–59 and 73 up | C0–B3 and C#5 up | Slot 9, pitched by the note (PERC's tom range). Tune is an offset. |

**The kit sits on the same keys as PERC's.** PERC's code subtracts 60 from the note and uses a 12-entry jump table (disassembly of `PERC.psyn` at `0xda28`), so its "Kick (C4)" is MIDI note 60. Its table pairs semitones: 60–61 kick, 62–63 snare, 64–65 and 66–67 two hi-hat variants, 68–69 cymbal, 70–71 percussion, everything else tom.

**Octave naming to confirm on the device.** The sequencer sends the step's note number to the synth unchanged (`mtSequencer.cpp` `sendNoteOn` → `sendMidiNoteOn(..., toSynth)`). The Tracker's own note-name table (`mtStructs.h` `mtNotes`, `kC5Note = 60`) calls note 60 "C5", one octave above PERC's label. If the pattern view uses that table for synth tracks, the kit shows as C5–C6 in a pattern. Either way DRMS and PERC kits land on the same keys.

### Slot tile (×9, 10 rows each)

| Param | Notes |
|---|---|
| Sound | Index into the catalogue. Changing it relabels Knob A and Knob B (`invalidatesOtherMetadata`). |
| Knob A, Knob B | Character axes, defined per sound. See "Sound catalogue". |
| Tune | 0 = the sound's home pitch. The range is set per sound (see below). Fixed slots: this is the pitch. Slot 9: offset from the played note. |
| Attack | 0 = instant. The range and curve are set per sound. |
| Decay | 50 % = the length the sound was designed with. The range and curve are set per sound. Drum-model sounds: drives the model's built-in decay. Other sounds: drives an amp-envelope decay. |
| Level, Pan | |
| Filter | DJ filter. Turning left from noon closes a low-pass, turning right opens a high-pass. Small dead zone at noon. Fixed mild resonance peak. |
| Chokes | None, or Slot 1–9. A hit on this slot silences the target. For two hats that cut each other, set it in both directions. |

### Voice tile (master, 23 of 30 rows)

Decay Scale (multiplies every slot's decay), Squash, Drive, Volume, the Squash amount for slots 1–9, the Drive amount for slots 1–9, and Voice Sleep (added by the firmware). It must be named "Voice" so the firmware adds Voice Sleep.

- **Drive.** The global knob changes the character as it turns: 0–33% warm tape-style rounding, 33–66% overdrive, 66–100% fuzz and hard clipping. Loudness stays roughly even across the range. Each slot's amount sets how much of the effect that slot gets.
- **Squash.** One "nasty" knob. 0 is true bypass. Low settings glue (slow attack, gentle ratio). The middle pumps. The top drops the ratio towards ∞, lowers the threshold hard, adds large automatic makeup gain and feeds a hard clipper. **The detector listens to the whole kit**, and each slot's amount blends that slot between clean and squashed. A slot left clean (for example the kick) still pumps the others.

### Tune, Attack, Decay: a common pattern, tuned per sound

The three knobs **mean** the same thing on every sound. Each sound's recipe sets **how far** they go and **how they curve**, because every sound is different.

- **Common to all sounds:**
  - the same three controls in the same places;
  - the same anchor points: Tune 0 = home pitch, Attack 0 = instant, Decay 50 % = the designed length;
  - the same display: Tune in semitones, Attack in ms, Decay in %.
- **Set per sound in the recipe row:**
  - the Tune range: a kick might go ±12 st, a tom ±24 st, a cymbal a few semitones;
  - the Attack range and curve: a pad-like texture can fade in slowly, a rim only a few ms;
  - the Decay range and curve: the shortest and longest the sound may go.

  The edges of each range sit where the sound stops being good, and the audition gallery decides where that is.
- **Decay has a single source per sound.** On drum-model sounds (Plaits bass drum, snare, hi-hat), Decay maps to the model's built-in decay, and the amp envelope only fades in and then stays open. Two decays in series would make the knob feel dead at one end. Non-drum sounds get an amp-envelope decay.
- Each recipe maps 0–100 % onto its source so that 50 % is the designed length. Decay Scale multiplies the result in the same way for both kinds of sound.

### Signal order

slot sound → slot envelope → Drive (per-slot amount) → Filter → Squash (kit detector, per-slot blend) → Volume

### Voices and polyphony

- The engine reports **one firmware voice** (`--max-voices 1`). That voice owns all 9 slots, so choke and the kit-wide Squash detector can work. Separate firmware voices cannot see each other.
- **The voice takes note-ons straight from the MIDI event** (it overrides `onMidiEvent`) and keeps them out of the SDK's held-note stack. The stack is a mono-synth note stack: when the newest held note is released, it calls `onNoteOn` again for the note under it. On a drum kit that is a ghost hit. Note-offs are ignored: every sound is a one-shot.
- **DRMS uses 1 of the Tracker's 8 synth voices.** The firmware shares 8 voices between its 3 synth parts (`kSynthMaxVoices`), so a whole kit leaves 7 for the other two parts.
- Inside that voice is a **pool of 4 sound engines**. At most 4 hits sound at once.
- Fixed slots are monophonic. A repeated hit reuses the slot's engine and retriggers it.
- Slot 9 is polyphonic. Each note takes its own engine, so tom fills and kalimba notes overlap.
- When the pool is full, a new hit takes the **quietest** engine, with a fade of about 2 ms. A choke frees an engine at once.
- An engine loads the model of the slot that takes it. Model switching per strike already works in the macro synth.

### Tiles and macros

There are 10 sections (9 slots + Voice), then macro tiles M1–M6. The Velocity tile (M7) does not fit, and that is accepted: velocity is set per step in the Tracker sequencer. The engine reads velocity from the note event and applies it to the hit level, so velocity works whether or not the Velocity macro has a tile.

### Default kit: 808

| Slot | Key | Sound | Chokes |
|---|---|---|---|
| 1 | C4 | 808 Kick | — |
| 2 | D4 | 808 Snare | — |
| 3 | E4 | 808 Closed Hat | Slot 4 |
| 4 | F4 | 808 Open Hat | Slot 3 |
| 5 | G4 | 808 Clap | — |
| 6 | A4 | 808 Cowbell | — |
| 7 | B4 | 808 Cymbal | — |
| 8 | C5 | 808 Rim Shot | — |
| 9 | C0–B3, C#5 up | 808 Tom (pitched) | — |

Drive and Squash are off by default, so the kit starts clean.

Default macros: to be chosen. Candidates are Decay Scale, Squash, Drive, and Knob A of slots 1–3.

### Sound catalogue

- Each sound is one table row:
  - the Plaits model, or a small non-Plaits generator;
  - fixed base values for Harmonics, Timbre and Morph;
  - the internal pitch drop and LPG settings;
  - two knob labels and two mapping curves, each moving several underlying parameters along a shaped path;
  - the sound's own Tune, Attack and Decay ranges and curves, and what Decay drives.
- **Target: 100 sounds in v1.** Rough split by family, adjusted to whatever sounds good:

| Family | Count |
|---|---|
| Kicks | 14 |
| Snares, claps, rims | 14 |
| Hats | 10 |
| Cymbals, rides | 8 |
| Toms, tuned drums, congas | 12 |
| Metal, bells, cowbells | 10 |
| Plucks (string, modal) | 8 |
| Clicks, zaps | 8 |
| Texture (particle, noise, shakers) | 8 |
| Vocal hits | 4 |
| Stabs | 4 |

- **A few small generators that are not Plaits.** The 808 clap needs a multi-burst noise envelope, and the 808 cowbell needs two detuned square oscillators through a band-pass filter. Neither exists as a Plaits model. These are small and cheap, and the default kit needs them.
- **Choosing sounds is a listening job.** A host-side audition tool renders every sound with sweeps of Knob A, Knob B and Decay into an HTML gallery. Shawn listens and approves sounds, and those listening sessions decide what ships. The automated distinctness test only catches knobs that do nothing or duplicate each other. It cannot judge whether a sound is good.
- Adding a sound means adding a row. **Rows are only appended, never reordered or removed**, because patches store the index.
- The menu names sounds, not models: "FM Tom", not "FM".
- Families to cover:
  - Kicks, snares, rims
  - Hats, cymbals, rides
  - Toms and tuned drums
  - Metal and bells
  - Plucks (string, modal)
  - Clicks and zaps
  - Texture (particle, noise)
  - Vocal hits (speech)
  - Stabs (chords)
  - Six-op FM and other models adjusted for percussion
- Example pairs: 808 Kick → Punch / Boom. Closed Hat → Metal / Air. Gong → Clang / Shimmer. Kalimba → Tine / Buzz.

### Icons

- **One icon per sound type** (the catalogue families: kick, snare, clap, rim, closed hat, open hat, cymbal, ride, tom, conga, bell, cowbell, pluck, click, zap, shaker, texture, vocal, stab). Each sound's recipe row names its type, so every sound has an icon.
- Delivered as an asset set in the repo: SVG masters, drawn in the Tracker's style (one colour, readable at tile size), plus 1-bit bitmap exports.
- **Where they can appear.** The audition gallery and README use them. On the device they cannot appear without a firmware change: the Patch Editor picks each tile's icon from 18 bitmaps built into the firmware, by words in the section name, and the plugin format has no icon field (`SynthPatchEditor.cpp` ~1430–1540, `displayStructs.h`, `psyn_plugin.h`). The firmware's own drum icons (Kick, Tom, Snare, Hihat, Cymbal, Percussion) are available to slot tiles by section name, at the cost of the tile's label becoming that word. DRMS uses these built-in drum icons on the device. Slot numbers are retained in full section and parameter names.

### Compatibility and naming

- Parameter IDs and catalogue indexes are append-only.
- Fixed instrument type ID: the macro synth uses 700 and Mote uses 77. Take an unused fixed ID, such as 701.
- Do not use "Mutable Instruments" or "Plaits" in the plugin name, the UI strings or the patch folder. Credit them in LICENSE and the README only.

## Verification required

1. **Every sound's two knobs are distinct.** A render test sweeps each knob of each sound and requires:
   - each knob moves a measurable feature (pitch drop, decay, spectral centroid, noise ratio);
   - the two knobs move *different* features;
   - each knob is audible across its whole range.

   Before trusting this check, prove it can fail (with a knob that does nothing, and with two identical knobs).
2. Choke, pool stealing, polyphony on slot 9, and the note map, including the black keys and both edges of the slot 9 range.
3. Squash: a slot at 0% stays bit-identical to dry and still drives the detector.
4. Velocity reaches the hit level with the Velocity tile hidden.
5. Patch round-trip through the firmware decoder. All the existing loader, emulator and size checks from the macro synth and Mote also apply.

## Risks to retire first, in the emulator

1. ~~**The one-voice design.**~~ **Retired at the firmware-logic level** (`spike/voice_routing/run.sh`). The spike compiles the firmware's own `InstrumentImpl.cpp` and the SDK's `CustomSynthVoice` natively and plays a 3-track drum pattern into a one-voice instrument:
   - 28 note-ons sent, 28 hits received, all on voice 0;
   - three notes on one step arrive in order, each with its own velocity;
   - control: with 4 voices the same allocator spreads 4 notes over 4 voices, and the test fails if the instrument is given 2 voices;
   - the SDK note stack, used as documented, turns the same 28 note-ons into 36 `onNoteOn` calls. That is the ghost-hit trap above.

   All tracks reach one instrument because each synth part is one `InstrumentImpl`, fed by MIDI channel. Not covered: the `.psyn` loader's wrapper (read, not run: it forwards every MIDI event to the plugin), and the device itself.
2. **Worst-case CPU:** 4 heavy engines (six-op FM, string, modal) sounding together, plus Drive, Filter and Squash, measured against the block budget. Also measure the cost of a model switch at strike time.
3. **Knob relabelling:** whether the Patch Editor refreshes the knob names live when Sound changes. This can only be confirmed on hardware. The fallback is generic "Knob A" and "Knob B" labels, with the sound's own names shown in the value text.

## Open

- The full list of 100 sounds, decided through the audition gallery.
- Factory patches beyond the 808 default, such as 909, a 606-style kit, a metallic kit and a texture kit.
- Default macro targets.
- A fixed type ID that does not clash with anything (701 is proposed).
