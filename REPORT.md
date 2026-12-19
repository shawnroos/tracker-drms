# DRMS 0.8.0 · Desktop verification

**Not tested on a Tracker. No listening approval yet.** This is an installable candidate for Tracker CE, not a hardware certification. All timings below are estimates for one plugin instance. No other synths were running.

## Binary and memory

Tracker CE revision `24e7d401c815c6336936ddaae8dbd4f7a5e30388`, GNU Arm Embedded 10.3-2021.10, Thumb-2 hard float. Exact sample rate: 44,100 Hz. Synth type 701, one firmware voice, four internal engines.

| Item | Bytes |
|---|---:|
| File, including 128-byte header and 983 relocation words | 317,228 |
| Code | 179,464 |
| Read-only data | 133,592 |
| Initialised data | 112 |
| Loaded image | 313,168 |
| BSS | 688 |
| Arena with metadata and voice alive | 428,352 |
| Peak arena, out of 1,966,080 | 428,768 (21.8%) |
| Audio stack high-water, limit 8,192 | 1,560 |

The image exceeds the largest factory example. Instead of using that example as an arbitrary ceiling, the loader check enforces the 25% arena budget, and the emulator checks actual peak use. Seven additional math symbols were checked against the sibling MACRO.elf. The static check accepts the SDK's aligned operator new and rejects surviving libc allocation functions. The emulator checks for audio-time allocation and host API violations.

## ARM instruction counts

The emulator counts MIDI, parameter callbacks and rendering together in each 128-sample block. Each test uses eight blocks, a strike in the first and fifth blocks, full Drive and Squash and active filters. Four-hit tests also change nine filters and nine character controls during playback. The final four-hit test switches from the chord model to Wood Block. Each row represents a source implementation, not every possible patch.

| Source | One mean | One max | Four mean | Four max |
|---|---:|---:|---:|---:|
| Analog kick | 91,169 | 98,218 | 216,237 | 233,212 |
| Analog snare | 96,668 | 105,643 | 235,062 | 254,909 |
| Square hat | 86,683 | 95,079 | 195,603 | 212,919 |
| Clap | 78,611 | 87,350 | 165,377 | 183,875 |
| Cowbell | 85,458 | 93,965 | 191,417 | 210,094 |
| Ring-modulated cymbal | 102,374 | 111,632 | 258,265 | 279,046 |
| Wood block | 127,369 | 137,179 | 358,376 | 378,210 |
| FM | 121,234 | 130,538 | 333,770 | 354,331 |
| Vocal | 118,942 | 128,493 | 325,143 | 344,866 |
| Membrane · Felt Kick | 84,742 | 93,604 | 190,605 | 209,080 |
| Particles · Seed Pod | 83,613 | 92,372 | 183,779 | 201,543 |
| Metal · Bell & Bow | 90,002 | 98,801 | 209,073 | 227,885 |
| Contact · Finger Snap | 86,669 | 95,234 | 196,169 | 214,275 |
| String · Palm Bass | 90,408 | 99,345 | 213,173 | 232,440 |
| Chord · Dub Chord | 89,020 | 97,721 | 206,673 | 224,790 |

A further 710 scenes cover all 142 recipes. Three bursts fill nine slot filter histories. The next busy block moves all three knobs, pan and filter on every slot, plus master Squash. Each recipe runs with full sends, half sends, half sends with four more simultaneous note-ons, and the same busy scene with all nine pitch envelopes at +48 st / 100 ms. The fifth scene adds Touch, alternate strokes, Morph and changes to Grip and Saturate. The busiest pitch scene without expression took 429,052 instructions. Rivet Crash led the six original models at 287,910. Wood Block hit the overall peak of **431,712** with expression active. Starting the 808 preview and rendering its first block took 106,264 instructions.

At two cycles per instruction the peak is 863,424 cycles, 49.6% of 1,741,497. The regression target is 50% (435,374.25 instructions), below the 60% ceiling (522,449.1). No model needed a concurrency cap. Setting DRMS_TEST_LIMIT to 10 made the emulator exit 1. The estimate does not simulate cache misses, other instruments or device scheduling. See `build/emu.json` after a build.

## What was checked

- The firmware routing spike sends 28 notes through one voice. Negative controls exercise the wrong voice count and the SDK held-note stack. Direct MIDI handling prevents key releases from firing held notes.
- Host ASan/UBSan tests cover every note number, repeated and overlapping hits, quietest stealing, recent-hit protection, queued hits, mutual and non-transitive chokes, velocity, pitch, clap timing, cowbell partials, knobs, live effects, dry isolation, compressor detection, silence and waking. The reference kick and hat stay within 3 dB through the tested Drive settings. The filter tests measure rejection on each side and exact bypass in the middle.
- The firmware loader checks the linked binary against the ELF, the header, relocations, callback rules and reference engines. The real ARM plugin supplies 145 parameters, nine 14-row slot sections, 19 Kit controls plus Voice Sleep and six macros. The emulator checks the golden metadata, changing Sound labels, 145 simultaneous parameter edits, a short patch, randomization, playback and note-off behaviour.
- Before the 0.1 ownership fix, a muted prior strike changed the next attack. With Wood Block, FM Zap and two vocal recipes, all 12 comparisons now match a fresh attack after reset, choke or stealing. A normal retrigger of the same owner can retain phase.
- Pitch Env and Pitch Decay occupy IDs 112–129. The SDK enum scanner stops at 127, so the plugin supplies the actual bound. ARM tests change depth and time separately on all nine slots, including IDs 128 and 129. At 1, 12 and 100 ms the native tests check the cubic contour and return to zero. Tests also measure a tom’s settled pitch, queued-hit latching, bypass and the 48-semitone extremes at both Tune limits on every recipe.
- In 0.2, all 500 original native dry hits and sweeps match 0.1 byte for byte. For the first 36 ARM audio blocks of each of 100 isolated hits with pitch off, 94 matched exactly and six differed by at most 2.98 × 10⁻⁸ full scale. Rubber Boot crossed a 16-bit rounding boundary. All 100 suggested bends changed the ARM output. All 32 prior patches keep their first 112 controls in the firmware replay; the extra envelope defaults off. The 808 demo matches exactly. The remaining 31 demos changed by less than 0.6 dB in total energy. The desk offers 100 suggested settings; the bank uses 196 bends in 288 slots. The 2 dB energy check applies to each suggested bend at home pitch, not arbitrary parameter combinations.
- All 142 names are unique. The first 100 names, order, axes and model IDs are pinned to a digest of the 0.4 listing. Each of the 19 types has at least three entries and distinct 32/64 pixel monochrome icons. Five-point sweeps measure energy duration, spectral centroid, flatness, pitch change and onset energy. Every adjacent quarter turn is checked as well as both halves and the full span. Of 1,704 adjacent intervals per mode, 46 in Classic and 24 in Morph fall below 0.035 whole-hit distance but clear 0.035 on the log octave-band spectrum of the first 256 or 1,024 samples. These are flagged as `Listen:` by `make test`, not treated as perceptual proof. Dead axes, duplicate axes and plateaus at each quarter are negative controls. Forty-eight settings per recipe (the A/B, Tune and Decay corners at minimum, centre and maximum C) check peak, finiteness and silence within ten seconds at normal Decay Scale. A listening pass must judge whether the differences are useful.
- All 42 new sounds have a pitch suggestion, covering all 19 categories. Six new kits use only these sounds. The bank now has 230 bent slots across 37 kits. Native tests check the snare wire and head separately, shaker impacts, ride pitch, two mechanical contacts, flam, tuned string damping and the triad, seventh and ninth of Dub Chord. These models use one internal hit lane each, including the chord.
- Controls 131–135 are Strokes, Touch, Grip, Knob Mode and Saturate. All 142 recipes changed at velocities 60 and 120 with full Touch. At 90, native hits matched bypass. In an ARM comparison of the first 70 blocks per sound at default settings, velocity 60 measured 2.44–10.28 dB below 90. Velocity 120 measured 1.82–9.21 dB above 90. These are energy comparisons, not loudness judgments.
- Native tests compare all three knobs against Classic on every recipe, including exact centre equality. Other checks cover the clap grace stroke, queued hits, live knobs, saturation after summing, symmetry, smoothing and bypass. The ARM checks cover all five chromatic strokes, the preview kick and Grip on selected drums.
- The Kit page keeps the short name Voice so the firmware adds Voice Sleep at ID 145. All nine selectors are on this page. Each Sound write invalidates metadata. Tracker CE reads the drum labels on section entry, not on every wheel turn. The plugin writes layout descriptors directly to avoid temporary allocations on each refresh. The emulator checks all 142 triples of names, the field IDs of every row, the two sends on each drum, randomization and a saved kit after switching back to defaults. This tests the data the editor receives, not the physical display.
- IDs 136–144 hold the third knobs. The stored range is 0.5–1.5. At ID 136, the old Voice Sleep value 1 is the new centre. CE resets 0 to the same default because it is out of range. The firmware nanopb decoder and desktop replay of CE’s range checks covered 420 archived patches from 0.1 through 0.7 with both Sleep values. The prior plugin parameters survived and Voice Sleep returned to On.
- At 50% C, all 852 native hits (142 sounds × three A/B pairs × two modes) matched 0.7 sample for sample. At velocity 90 the first 70 ARM blocks matched exactly for 137 of 142 default hits. The largest absolute difference was 0.00001737 full scale. Of the 890 prior WAVs, 888 matched byte for byte. Glass House differed by one 16-bit count on two samples and Tin Spring on one sample.
- The third movement must leave a residual of at least 0.045 after projecting its energy-normalized, time-resolved spectrum change onto the A/B changes. This rejects gain-only differences and linear combinations. In each mode, four A/B corners and two intermediate pairs must retain measurable movement on both sides of centre. These measurements do not guarantee perceptually independent controls. A clean source snapshot with the pinned dependencies reproduced the ARM binary byte for byte.
- Randomize Patch now selects all nine sounds. The ARM test starts from muted, filtered slots and an enabled preview. Across 257 distinct rolls it checks the role of each slot, nine unique sounds per kit, coverage of all 142 sounds, normal hat chokes, preview bypass and unchanged master settings. Each kick and snare selection gets an audio check. An encoded random patch goes through the firmware decoder and reproduces both attacks exactly.
- Tracker CE disables audio interrupts while it invokes Randomize Patch and delivers the parameter batch. The SDK C++ adapter temporarily allocated 320 bytes in this callback, including on the 0.4 engine. DRMS now uses the host's C parameter writer for this callback alone. The emulator checks the callback with the audio-path restrictions enabled and verifies all 118 writes. On 0.8, the plugin took 121,636 instructions for seed 1234 including nine editor rebuilds and delivery of all 145 plugin parameters. This excludes the firmware’s own work, including rebuilding its vectors and strings.
- Preview uses ID 130. With it off, MIDI 60 still plays a kick. With it on, only MIDI 60 enters the SDK held-note stack. Tracker routes release through `handlesNote`, so ignoring the stack for this key would lose button-up. ARM tests cover unrelated releases, disabling or changing the groove, reset, velocity zero, retrigger and one-pass completion. The default 808 groove starts with kick and hat; after an early release its output matches those two hits alone.
- The 38 preview patches differ from their normal versions only at ID 130. For every kit, the ARM preview triggered by a single MIDI 60 at velocity 100 matched the manually sequenced gallery performance sample for sample before the gallery fade. For the historical 0.5 comparison, all 632 earlier gallery WAVs and 64 factory patches matched 0.4 byte for byte.
- The firmware nanopb decoder reads all 38 kits and 38 preview copies. The 808 equals Init, and all 422 factory reference patches round-trip byte for byte. Truncated and out-of-range controls fail. The loudest demo peaks at 0.463 (Foundry). The original ARM test patterns peak at 0.315 (808), 0.458 (909), 0.287 (606), 0.380 (Metal) and 0.420 (Texture).
- The listening desk has 1,032 verified WAVs plus 320 equal-energy comparisons across 16 sounds. Browser checks covered playback time advancing, the New only filter (6 kits, 42 sounds), model search, Escape and the 390 px layout. The release test checks the manifest, compares every archived byte, exercises install/update against a mock System card, runs the archived plugin and rejects five invalid bundles. Hidden .system installation is manual.
- The mutation harness rebuilds 53 separate host defects in scratch directories and corrupts fifteen independent metadata fields. The native randomizer test reached all 120 kick/snare pairs across 65,536 seeds. Every roll put a kick on C5 and a snare on D5. Its five mutations replace the kick or snare, freeze the seed, remove the pitch drops or let Preview intercept C5. Compilation errors and unexpected test failures do not count. During development it found an ineffective recipe-selection assertion; the test now compares the actual snare samples.

## Differences from the plan

The kit bank expanded from five to 38 patches. The Tracker grid now uses the stock drum icons rather than nine generic gears. Slot numbers stay in full section and parameter names. The icons show the default roles, not dynamic recipe types. This was verified against the firmware's label rules in the emulator, not on a physical display.

The ABI is tested on ARM in Unicorn instead of a second C++ mock host. The catalogue measurements use NumPy on the sanitizer-built native renderer. The kit scans four owners rather than storing a second slot-to-engine index. The typed table in `src/drms_params.h` drives metadata, defaults, formatting, handlers and macros. The Python contract stays independent. Reusable seed recipes and compile-time variations replace 100 hand-expanded structs. Wood Block, Clap and Cowbell use native damping or tails. The six new sources use the shared amplitude envelope and shape the relative decay of individual components. Drive uses calibrated shaper coefficients rather than a separate gain table. Trigger and pitch arrive together, so the original CV delay is disabled. See the [DSP patch log](third_party/mi/PATCHES.md).

The gallery uses the emulated kit patterns but native individual hits. Waveform checks do not establish subjective tone, smoothness of every filter transition, exact designed duration by ear, or keyboard feel. The CPU scenes sample models and automation, not an exhaustive proof over continuous controls. The download of the Mac toolchain archive was not tested from an empty cache.

## Five-minute device check

1. With the card backed up, install on a spare card for each model. Check boot, the DRMS name, all 38 patches, existing synths and a saved project's reload. In Load Patch → Previews, hold Preview on 808, release early, then scroll to Roller and Ghost Choir. Check the different tempos. Load the normal 808 and confirm the same button now plays one kick. Save a custom kit with Voice → Preview set and reload it.
2. Find MIDI 60, note the Tracker octave label, and play the nine slots and black-key aliases. Play a four-track chord and a fifth hit. Check for dropouts, lost attacks or clicks, including repeated hats and pitched toms.
3. Release a hat while holding a kick. Listen for an extra kick. Reverse the two hats on one step, then test a different choke pair. Compare velocity 40 with 127.
4. Hold Shift in Edit Patch and press Randomize Patch several times. Check C5 and D5, press Save, name a kit and reload it. Check ten section tiles, six macros, Voice Sleep and no Velocity tile. In Voice → Kit, set 1 C5 to Felt Kick. Open Kick and check Beater, Pillow and Shell. Change 1 C5 back to Analog Kick, reopen Kick and check Punch, Click and Weight. Save the third knob away from centre, reload it and verify its value. Check that an old patch restores all nine third knobs at 50% and Voice Sleep On. Try different choices on two parts and listen for clicks while scrolling or randomizing. Check that each drum’s Drive Send and Squash Send act on that drum alone. Tune steps are about 1/200 of the stored range; check whether the desired semitones are reachable. On slot 9, change Pitch Env and Pitch Decay independently, then save and reload. Sweep Drive, Filter, Squash and Saturate. Compare the alternate strokes, light and hard steps with Touch, M6 Grip and both knob modes. Check a saved 0.3 kit with its old M6 assignment. Check dry-kick ducking, tail length, silence and wake.
5. Run four Wood Blocks with moving filters and both effects, then add other instruments. Check the device CPU meter and listen for glitches. Save and reload edited parameters. Approve or reject the catalogue separately in the listening desk.
