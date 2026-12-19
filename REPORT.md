# DRMS 0.10.1 · Desktop verification

**Not tested on a Tracker. No listening approval yet.** This is an installable candidate for Tracker CE, not a hardware certification. All timings below are estimates for one plugin instance. No other synths were running.

## Binary and memory

Tracker CE revision `24e7d401c815c6336936ddaae8dbd4f7a5e30388`, GNU Arm Embedded 10.3-2021.10, Thumb-2 hard float. Exact sample rate: 44,100 Hz. Synth type 701, one firmware voice, four internal engines.

| Item | Bytes |
|---|---:|
| File, including 128-byte header and 1,009 relocation words | 323,612 |
| Code | 184,696 |
| Read-only data | 134,640 |
| Initialised data | 112 |
| Loaded image | 319,448 |
| BSS | 704 |
| Arena with metadata and voice alive | 434,688 |
| Peak arena, out of 1,966,080 | 435,104 (22.1%) |
| Audio stack high-water, limit 8,192 | 1,560 |

The image exceeds the largest factory example. Instead of using that example as an arbitrary ceiling, the loader check enforces the 25% arena budget, and the emulator checks actual peak use. Seven additional math symbols were checked against the sibling MACRO.elf. The static check accepts the SDK's aligned operator new and rejects surviving libc allocation functions. The emulator checks for audio-time allocation and host API violations.

## ARM instruction counts

The emulator counts MIDI, parameter callbacks and rendering together in each 128-sample block. Each test uses eight blocks, a strike in the first and fifth blocks, full Drive and Squash and active filters. Four-hit tests also change nine filters and nine character controls during playback. The final four-hit test switches from the chord model to Wood Block. Each row represents a source implementation, not every possible patch.

| Source | One mean | One max | Four mean | Four max |
|---|---:|---:|---:|---:|
| Analog kick | 89,238 | 95,971 | 209,714 | 226,458 |
| Analog snare | 94,716 | 103,374 | 228,453 | 248,067 |
| Square hat | 84,741 | 92,821 | 189,037 | 206,121 |
| Clap | 76,713 | 85,139 | 159,001 | 177,297 |
| Cowbell | 83,567 | 91,753 | 185,050 | 203,480 |
| Ring-modulated cymbal | 100,443 | 109,385 | 251,745 | 272,312 |
| Wood block | 125,591 | 135,173 | 352,457 | 372,120 |
| FM | 120,711 | 129,732 | 332,880 | 353,341 |
| Vocal | 118,420 | 127,687 | 324,254 | 343,876 |
| Membrane · Felt Kick | 84,209 | 92,787 | 189,673 | 208,046 |
| Particles · Seed Pod | 83,080 | 91,555 | 182,846 | 200,509 |
| Metal · Bell & Bow | 89,469 | 97,984 | 208,140 | 226,851 |
| Contact · Finger Snap | 86,135 | 94,417 | 195,236 | 213,241 |
| String · Palm Bass | 89,875 | 98,528 | 212,240 | 231,406 |
| Chord · Dub Chord | 88,487 | 96,904 | 205,741 | 223,756 |

The emulator runs eight automation scenes per sound, **1,136 scenes** in total. Each scene fills nine filter histories before changing all three knobs, pan, filter and Squash in one block. The first two use full and half sends. Each additional scene adds one load: four note-ons, nine pitch drops, expression, Kit A/B/C, the remaining macros, then all nine levels and both sets of sends.

Wood Block reached **433,331 instructions** with all controls in the last scene moving. Rivet Crash led the six original models at 294,861. The pitch scene peaked at 423,034. Starting the 808 preview and rendering its first block took 103,107 instructions.

At two cycles per instruction the peak is 866,662 cycles, 49.8% of 1,741,497. The regression target is 50% (435,374.25 instructions), below the 60% ceiling (522,449.1). No model needed a concurrency cap. Setting DRMS_TEST_LIMIT to 10 made the emulator exit 1. The estimate does not simulate cache misses, other instruments or device scheduling. See `build/emu.json` after a build.

## 0.10.1 review and regression checks

| Test | 0.10.0 | 0.10.1 |
|---|---:|---:|
| Missing main strikes in 54 clap flams | 17 | 0 |
| Wood Block, six macros moving (instructions) | 436,801 | 427,498 |
| Same block plus nine levels and 18 sends | 442,634 | 433,331 |

- A quiet grace note sometimes ended the lane before the main clap at 28 ms. The generator now keeps the lane active until it sends the last burst. The 54 cases cover six claps, three Crowd positions and velocities 10, 72 and 127. The other 37 flams matched the old ARM output exactly.
- The mixer now calculates one Drive curve for all nine sends. Sources with internal decay skip the extra amplitude decay calculation. Compared with 0.10.0, the largest absolute difference was below 0.00000004 full scale across 142 default attacks and 284 live sweeps.
- Of 1,360 gallery WAVs, 1,345 matched 0.10.0 byte for byte. In 15 kit recordings, 18 samples differed by one 16-bit count each. All 92 kit and preview patches matched exactly.
- The compiler rejects unsupported character mappings and conflicting uses of the exciter slot. Compatibility tests pin the order of all 142 sounds and 46 previews. The release test compares all 92 patch files against the 0.10.0 bank.

## What was checked

- The firmware routing spike sends 28 notes through one voice. Negative controls exercise the wrong voice count and the SDK held-note stack. Direct MIDI handling prevents key releases from firing held notes.
- Host ASan/UBSan tests cover every note number, repeated and overlapping hits, quietest stealing, recent-hit protection, queued hits, mutual and non-transitive chokes, velocity, pitch, clap timing, cowbell partials, knobs, live effects, dry isolation, compressor detection, silence and waking. The reference kick and hat stay within 3 dB through the tested Drive settings. The filter tests measure rejection on each side and exact bypass in the middle.
- The firmware loader checks the linked binary against the ELF, the header, relocations, callback rules and reference engines. The real ARM plugin supplies 148 parameters, nine 14-row slot sections, 22 Kit controls plus Voice Sleep and six macros. The emulator checks the golden metadata, changing Sound labels, 148 simultaneous parameter edits, a short patch, randomization, playback and note-off behaviour.
- Before the 0.1 ownership fix, a muted prior strike changed the next attack. With Wood Block, FM Zap and two vocal recipes, all 12 comparisons now match a fresh attack after reset, choke or stealing. A normal retrigger of the same owner can retain phase.
- Pitch Env and Pitch Decay occupy IDs 112–129. The SDK enum scanner stops at 127, so the plugin supplies the actual bound. ARM tests change depth and time separately on all nine slots, including IDs 128 and 129. At 1, 12 and 100 ms the native tests check the cubic contour and return to zero. Tests also measure a tom’s settled pitch, queued-hit latching, bypass and the 48-semitone extremes at both Tune limits on every recipe.
- In 0.2, all 500 original native dry hits and sweeps match 0.1 byte for byte. For the first 36 ARM audio blocks of each of 100 isolated hits with pitch off, 94 matched exactly and six differed by at most 2.98 × 10⁻⁸ full scale. Rubber Boot crossed a 16-bit rounding boundary. All 100 suggested bends changed the ARM output. All 32 prior patches keep their first 112 controls in the firmware replay; the extra envelope defaults off. The 808 demo matches exactly. The remaining 31 demos changed by less than 0.6 dB in total energy. The desk offers 100 suggested settings; the bank uses 196 bends in 288 slots. The 2 dB energy check applies to each suggested bend at home pitch, not arbitrary parameter combinations.
- All 142 names are unique. The first 100 names, order, axes and model IDs are pinned to a digest of the 0.4 listing. Each of the 19 types has at least three entries and distinct 32/64 pixel monochrome icons. Five-point sweeps measure energy duration, spectral centroid, flatness, pitch change and onset energy. Every adjacent quarter turn is checked as well as both halves and the full span. Of 1,704 adjacent intervals per mode, 46 in Classic and 24 in Morph fall below 0.035 whole-hit distance but clear 0.035 on the log octave-band spectrum of the first 256 or 1,024 samples. These are flagged as `Listen:` by `make test`, not treated as perceptual proof. Dead axes, duplicate axes and plateaus at each quarter are negative controls. Forty-eight settings per recipe (the A/B, Tune and Decay corners at minimum, centre and maximum C) check peak, finiteness and silence within ten seconds at normal Decay Scale. A listening pass must judge whether the differences are useful.
- All 42 new sounds have a pitch suggestion, covering all 19 categories. Six new kits use only these sounds. The bank now has 277 bent slots across 45 kits. Native tests check the snare wire and head separately, shaker impacts, ride pitch, two mechanical contacts, flam, tuned string damping and the triad, seventh and ninth of Dub Chord. These models use one internal hit lane each, including the chord.
- Controls 131–135 are Strokes, Touch, Grip, Knob Mode and Saturate. All 142 recipes changed at velocities 60 and 120 with full Touch. At 90, native hits matched bypass. In an ARM comparison of the first 70 blocks per sound at default settings, velocity 60 measured 2.44–10.28 dB below 90. Velocity 120 measured 1.82–9.21 dB above 90. These are energy comparisons, not loudness judgments.
- Native tests compare all three knobs against Classic on every recipe, including exact centre equality. Other checks cover the clap grace stroke, queued hits, live knobs, saturation after summing, symmetry, smoothing and bypass. The ARM checks cover all five chromatic strokes, the preview kick and Grip on selected drums.
- The Kit page keeps the short name Voice so the firmware adds Voice Sleep at ID 148. All nine selectors are on this page. Each Sound write invalidates metadata. Tracker CE reads the drum labels on section entry, not on every wheel turn. The plugin writes layout descriptors directly to avoid temporary allocations on each refresh. The emulator checks all 142 triples of names, the field IDs of every row, the two sends on each drum, randomization and a saved kit after switching back to defaults. This tests the data the editor receives, not the physical display.
- Kit A, B and C occupy IDs 145–147. Each macro uses one bipolar modifier at full depth. Tracker stores at most six modifiers per macro, so DRMS applies the change to all nine drums. It keeps local settings separate from current positions. The ARM test replays CE’s additive macro math and compares both directions with direct edits on all 27 slot/axis pairs. A second check moves all three during four simultaneous hits, edits a local knob and returns to neutral in Classic and Morph. These tests check the plugin callbacks, not the physical controller.
- In the 0.10.0 archive comparison, all 92 kit and preview files matched 0.9 byte for byte after removing the three appended controls and restoring the prior M4–M6 assignments. All 1,360 gallery WAVs matched 0.9 without modification. The parameter migration replay covered 588 archived patches from 0.1 through 0.9 with both prior Sleep values.
- The previous Sleep position at 145 maps to Kit A. On (1) is neutral. Off (0) falls outside the 0.5–1.5 range and the firmware restores the same neutral default. Pre-0.10 patches therefore load with all three kit offsets neutral and Voice Sleep On. The firmware reads older macro assignments from the patch instead of replacing them with the new defaults.
- IDs 136–144 hold the third knobs. The stored range is 0.5–1.5. At ID 136, the old Voice Sleep value 1 is the new centre. CE resets 0 to the same default because it is out of range. The firmware nanopb decoder and desktop replay of CE’s range checks covered 420 archived patches from 0.1 through 0.7 with both Sleep values. The prior plugin parameters survived and Voice Sleep returned to On.
- At 50% C, all 852 native hits (142 sounds × three A/B pairs × two modes) matched 0.7 sample for sample. At velocity 90 the first 70 ARM blocks matched exactly for 137 of 142 default hits. The largest absolute difference was 0.00001737 full scale. Of the 890 prior WAVs, 888 matched byte for byte. Glass House differed by one 16-bit count on two samples and Tin Spring on one sample.
- The third movement must leave a residual of at least 0.045 after projecting its energy-normalized, time-resolved spectrum change onto the A/B changes. This rejects gain-only differences and linear combinations. In each mode, four A/B corners and two intermediate pairs must retain measurable movement on both sides of centre. These measurements do not guarantee perceptually independent controls. A clean source snapshot with the pinned dependencies reproduced the ARM binary byte for byte.
- Randomize Patch now selects all nine sounds. The ARM test starts from muted, filtered slots and an enabled preview. Across 257 distinct rolls it checks the role of each slot, nine unique sounds per kit, coverage of all 142 sounds, normal hat chokes, preview bypass and unchanged master settings. Each kick and snare selection gets an audio check. An encoded random patch goes through the firmware decoder and reproduces both attacks exactly.
- Tracker CE disables audio interrupts while it invokes Randomize Patch and delivers the parameter batch. The SDK C++ adapter temporarily allocated 320 bytes in this callback, including on the 0.4 engine. DRMS now uses the host's C parameter writer for this callback alone. The emulator checks the callback with the audio-path restrictions enabled and verifies all 118 writes. On 0.10.1, the plugin took 126,658 instructions for seed 1234 including nine editor rebuilds and delivery of all 148 plugin parameters. This excludes the firmware’s own work, including rebuilding its vectors and strings.
- Preview uses ID 130. With it off, MIDI 60 still plays a kick. With it on, only MIDI 60 enters the SDK held-note stack. Tracker routes release through `handlesNote`, so ignoring the stack for this key would lose button-up. ARM tests cover unrelated releases, disabling or changing the groove, reset, velocity zero, retrigger and one-pass completion. The default 808 groove starts with kick and hat; after an early release its output matches those two hits alone.
- The eight Hybrids use all 15 third-knob behaviours. Each has a distinct pitched phrase. The 37 revised kits have 178 character edits, the eight new kits have 49 and the 808 has none. At the authored A/B, pitch and local decay settings, isolated hits changed by −2.98 to +2.29 dB in the native renderer. Whole stereo grooves changed by −0.62 to +0.43 dB before energy matching. Neither measurement estimates perceived loudness.
- With the previous macro layout restored and the third knobs centred, all 76 prior patch files match the 0.8 archive byte for byte. All 38 prior groove renders match the 0.8 PCM samples at those settings. The prior Preview values are unchanged. The new grooves use values 40–47. In 0.9, the first 70 ARM blocks of all 142 default hits at velocity 90 matched 0.8 exactly. The firmware replay covered 496 archived patches through 0.8 with both Voice Sleep values. It also preserved a custom spread of nine third-knob values and both Sleep choices in the 0.8 layout.
- The 46 preview patches differ from their normal versions only at ID 130. For every kit, the ARM preview triggered by a single MIDI 60 at velocity 100 matched the manually sequenced gallery performance sample for sample before the gallery fade. For the historical 0.5 comparison, all 632 earlier gallery WAVs and 64 factory patches matched 0.4 byte for byte.
- The firmware nanopb decoder reads all 46 kits and 46 preview copies. The 808 equals Init, and all 422 factory reference patches round-trip byte for byte. Truncated and out-of-range controls fail. The loudest demo peaks at 0.493 (Top Floor). The original ARM test patterns peak at 0.315 (808), 0.433 (909), 0.281 (606), 0.380 (Metal) and 0.420 (Texture).
- The listening desk has 1,040 verified WAVs plus 320 equal-energy comparisons across 16 sounds and 45 stereo kit A/B pages. Browser checks covered playback time advancing, the New only filter (8 kits), Original models (42 sounds), switching A/B without restarting the loop, model search, Escape and the 390 px layout. The release test checks the manifest, compares every archived byte, exercises install/update against a mock System card, runs the archived plugin and rejects five invalid bundles. Hidden .system installation is manual.
- The mutation harness rebuilds 58 separate host defects in scratch directories and corrupts 18 independent metadata fields. The native randomizer test reached all 120 kick/snare pairs across 65,536 seeds. Every roll put a kick on C5 and a snare on D5. Its five mutations replace the kick or snare, freeze the seed, remove the pitch drops or let Preview intercept C5. Compilation errors and unexpected test failures do not count. During development it found an ineffective recipe-selection assertion; the test now compares the actual snare samples.

## Differences from the plan

The kit bank expanded from five to 46 patches. The Tracker grid now uses the stock drum icons rather than nine generic gears. Slot numbers stay in full section and parameter names. The icons show the default roles, not dynamic recipe types. This was verified against the firmware's label rules in the emulator, not on a physical display.

The ABI is tested on ARM in Unicorn instead of a second C++ mock host. The catalogue measurements use NumPy on the sanitizer-built native renderer. The kit scans four owners rather than storing a second slot-to-engine index. The typed table in `src/drms_params.h` drives metadata, defaults, formatting, handlers and macros. The Python contract stays independent. Reusable seed recipes and compile-time variations replace 100 hand-expanded structs. Wood Block, Clap and Cowbell use native damping or tails. The six new sources use the shared amplitude envelope and shape the relative decay of individual components. Drive uses calibrated shaper coefficients rather than a separate gain table. Trigger and pitch arrive together, so the original CV delay is disabled. See the [DSP patch log](third_party/mi/PATCHES.md).

The gallery uses the emulated kit patterns but native individual hits. Waveform checks do not establish subjective tone, smoothness of every filter transition, exact designed duration by ear, or keyboard feel. The CPU scenes sample models and automation, not an exhaustive proof over continuous controls. The download of the Mac toolchain archive was not tested from an empty cache.

## Five-minute device check

1. With the card backed up, install on a spare card for each model. Check boot, the DRMS name, all 46 patches, existing synths and a saved project's reload. In Load Patch → Previews, hold Preview on 808, release early, then scroll to Roller and Ghost Choir. Check the different tempos. Load the normal 808 and confirm the same button now plays one kick. Save a custom kit with Voice → Preview set and reload it.
2. Find MIDI 60, note the Tracker octave label, and play the nine slots and black-key aliases. Play a four-track chord and a fifth hit. Check for dropouts, lost attacks or clicks, including repeated hats and pitched toms.
3. Release a hat while holding a kick. Listen for an extra kick. Reverse the two hats on one step, then test a different choke pair. Compare velocity 40 with 127.
4. Hold Shift in Edit Patch and press Randomize Patch several times. Check C5 and D5, press Save, name a kit and reload it. Check ten section tiles, six macros, Voice Sleep and no Velocity tile. In Voice → Kit, set 1 C5 to Felt Kick. Open Kick and check Beater, Pillow and Shell. Change 1 C5 back to Analog Kick, reopen Kick and check Punch, Click and Weight. Save the third knob away from centre, reload it and verify its value. Check that a pre-0.8 patch restores all nine third knobs at 50% and Voice Sleep On. Try different choices on two parts and listen for clicks while scrolling or randomizing. Check that each drum’s Drive Send and Squash Send act on that drum alone. Tune steps are about 1/200 of the stored range; check whether the desired semitones are reachable. On slot 9, change Pitch Env and Pitch Decay independently, then save and reload. Sweep Drive, Filter, Squash and Saturate. Compare the alternate strokes, light and hard steps with Touch, Grip and both knob modes. On a new kit sweep M4, M5 and M6 in both directions. Check the first, second and third knobs by ear across drums. Re-centre the macros and compare with a fresh load. Check that a saved 0.9 kit retains M6 Grip and loads with Voice Sleep On. Check a saved 0.3 kit with its old M6 assignment. Check dry-kick ducking, tail length, silence and wake.
5. Run four Wood Blocks with moving filters and both effects, then add other instruments. Check the device CPU meter and listen for glitches. Save and reload edited parameters. Approve or reject the catalogue separately in the listening desk.
