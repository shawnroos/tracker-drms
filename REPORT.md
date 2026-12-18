# DRMS 0.2.0 · Desktop verification

**Not tested on a Tracker. No listening approval yet.** This is an installable candidate for Tracker CE, not a hardware certification. All timings below are estimates for one plugin instance. No other synths were running.

## Binary and memory

Tracker CE revision `24e7d401c815c6336936ddaae8dbd4f7a5e30388`, GNU Arm Embedded 10.3-2021.10, Thumb-2 hard float. Exact sample rate: 44,100 Hz. Synth type 701, one firmware voice, four internal engines.

| Item | Bytes |
|---|---:|
| File, including 128-byte header and 873 relocation words | 292,436 |
| Code | 170,696 |
| Read-only data | 118,008 |
| Initialised data | 112 |
| Loaded image | 288,816 |
| BSS | 552 |
| Arena with metadata and voice alive | 402,944 |
| Peak arena, out of 1,966,080 | 403,360 (20.5%) |
| Audio stack high-water, limit 8,192 | 1,464 |

The image exceeds the largest factory example. Instead of using that example as an arbitrary ceiling, the loader check enforces the 25% arena budget, and the emulator checks actual peak use. Seven additional math symbols were checked against the sibling MACRO.elf. The static check accepts the SDK's aligned operator new and rejects surviving libc allocation functions. The emulator checks for audio-time allocation and host API violations.

## ARM instruction counts

The emulator counts MIDI, parameter callbacks and rendering together in each 128-sample block. Each test uses eight blocks, a strike in the first and fifth blocks, full Drive and Squash and active filters. Four-hit tests also change nine filters and nine character controls during playback. The last test changes all four voice models from vocal to wood block. Each row represents a source implementation, not every possible patch.

| Source | One mean | One max | Four mean | Four max |
|---|---:|---:|---:|---:|
| Analog kick | 90,234 | 96,673 | 213,924 | 226,163 |
| Analog snare | 95,759 | 104,121 | 232,845 | 247,972 |
| Square hat | 85,256 | 93,024 | 191,317 | 203,862 |
| Clap | 77,526 | 85,638 | 162,426 | 176,102 |
| Cowbell | 83,620 | 91,489 | 185,470 | 199,301 |
| Ring-modulated cymbal | 100,937 | 109,570 | 253,936 | 269,929 |
| FM | 118,399 | 127,040 | 323,853 | 339,486 |
| Vocal | 117,835 | 126,748 | 321,461 | 336,405 |
| Wood block | 127,819 | 137,064 | 361,600 | 376,841 |

A further 400 scenes cover all 100 recipes. Three bursts fill nine slot filter histories. The next busy block moves both knobs, pan and filter on every slot, plus master Squash. Each recipe runs with full sends, half sends, half sends with four more simultaneous note-ons, and the same busy scene with all nine pitch envelopes at +48 st / 100 ms. Organ Cut with full sends took 384,800 instructions. The maximum was **425,425** for Wood Block with half sends and simultaneous edits and notes. The busiest pitch-enabled block took 424,567.

At two cycles per instruction the peak is 850,850 cycles, 48.9% of 1,741,497. The regression target is 50% (435,374.25 instructions), below the 60% ceiling (522,449.1). No model needed a concurrency cap. Setting DRMS_TEST_LIMIT to 10 made the emulator exit 1. The estimate does not simulate cache misses, other instruments or device scheduling. See `build/emu.json` after a build.

## What was checked

- The firmware routing spike sends 28 notes through one voice. Negative controls exercise the wrong voice count and the SDK held-note stack. Direct MIDI handling prevents key releases from firing held notes.
- Host ASan/UBSan tests cover every note number, repeated and overlapping hits, quietest stealing, recent-hit protection, queued hits, mutual and non-transitive chokes, velocity, pitch, clap timing, cowbell partials, knobs, live effects, dry isolation, compressor detection, silence and waking. The reference kick and hat stay within 3 dB through the tested Drive settings. The filter tests measure rejection on each side and exact bypass in the middle.
- The firmware loader checks the linked binary against the ELF, the header, relocations, callback rules and reference engines. The real ARM plugin supplies 130 parameters, nine 12-row slot sections, 22 Voice controls plus Voice Sleep and six macros. The emulator checks the golden metadata, changing Sound labels, 130 simultaneous parameter edits, a short patch, randomization, playback and note-off behaviour.
- Before the 0.1 ownership fix, a muted prior strike changed the next attack. With Wood Block, FM Zap and two vocal recipes, all 12 comparisons now match a fresh attack after reset, choke or stealing. A normal retrigger of the same owner can retain phase.
- Pitch Env and Pitch Decay occupy IDs 112–129. The SDK enum scanner stops at 127, so the plugin supplies the actual bound. ARM tests change depth and time separately on all nine slots, including IDs 128 and 129. At 1, 12 and 100 ms the native tests check the cubic contour and return to zero. Tests also measure a tom’s settled pitch, queued-hit latching, bypass and the 48-semitone extremes at both Tune limits on every recipe.
- All 500 original native dry hits and sweeps match 0.1 byte for byte. For the first 36 ARM audio blocks of each of 100 isolated hits with pitch off, 94 matched exactly and six differed by at most 2.98 × 10⁻⁸ full scale. Rubber Boot crossed a 16-bit rounding boundary. All 100 suggested bends changed the ARM output. All 32 prior patches keep their first 112 controls in the firmware replay; the extra envelope defaults off. The 808 demo matches exactly. The remaining 31 demos changed by less than 0.6 dB in total energy. The desk offers 100 suggested settings; the bank uses 196 bends in 288 slots. The 2 dB energy check applies to each suggested bend at home pitch, not arbitrary parameter combinations.
- All 100 names are unique. Each of the 19 types has at least three entries and distinct 32/64 pixel monochrome icons. Five-point sweeps measure energy duration, spectral centroid, flatness, pitch change and onset energy. Every adjacent quarter turn is checked as well as both halves and the full span. Of 800 adjacent intervals, 28 fall below 0.035 whole-hit distance but clear 0.035 on the log octave-band spectrum of the first 256 or 1,024 samples. These are flagged as `Listen:` by `make test`, not treated as perceptual proof. Dead axes, duplicate axes and plateaus at each quarter are negative controls. Sixteen corners per recipe check peak, finiteness and silence within ten seconds at normal Decay Scale. A listening pass must judge whether the differences are useful.
- The firmware nanopb decoder reads all 32 kits. The 808 equals Init, and all 422 factory reference patches round-trip byte for byte. Truncated and out-of-range controls fail. The loudest demo peaks at 0.463 (Foundry). The original ARM test patterns peak at 0.315 (808), 0.458 (909), 0.287 (606), 0.380 (Metal) and 0.420 (Texture).
- The listening desk has 632 verified WAVs. Browser checks covered playback time advancing, search, shortlist filtering, Escape and mobile layout. The release test checks the manifest, compares every archived byte, exercises install/update against a mock System card, runs the archived plugin and rejects four invalid bundles. Hidden .system installation is manual.
- The mutation harness rebuilds 35 separate host defects in scratch directories and corrupts four independent metadata fields. Compilation errors and unexpected test failures do not count. During development it found an ineffective recipe-selection assertion; the test now compares the actual snare samples.

## Differences from the plan

The kit bank expanded from five to 32 patches. The Tracker grid now uses the stock drum icons rather than nine generic gears. Slot numbers stay in full section and parameter names. The icons show the default roles, not dynamic recipe types. This was verified against the firmware's label rules in the emulator, not on a physical display.

The ABI is tested on ARM in Unicorn instead of a second C++ mock host. The catalogue measurements use NumPy on the sanitizer-built native renderer. The kit scans four owners rather than storing a second slot-to-engine index. The typed table in `src/drms_params.h` drives metadata, defaults, formatting, handlers and macros. The Python contract stays independent. Reusable seed recipes and compile-time variations replace 100 hand-expanded structs. Wood Block and the generators use their native damping or tails, not a redundant second decay. Drive uses calibrated shaper coefficients rather than a separate gain table. Trigger and pitch arrive together, so the original CV delay is disabled. See the [DSP patch log](third_party/mi/PATCHES.md).

The gallery uses the emulated kit patterns but native individual hits. Waveform checks do not establish subjective tone, smoothness of every filter transition, exact designed duration by ear, or keyboard feel. The CPU scenes sample models and automation, not an exhaustive proof over continuous controls. The download of the Mac toolchain archive was not tested from an empty cache.

## Five-minute device check

1. With the card backed up, install on a spare card for each model. Check boot, the DRMS name, all 32 patches, existing synths and a saved project's reload.
2. Find MIDI 60, note the Tracker octave label, and play the nine slots and black-key aliases. Play a four-track chord and a fifth hit. Check for dropouts, lost attacks or clicks, including repeated hats and pitched toms.
3. Release a hat while holding a kick. Listen for an extra kick. Reverse the two hats on one step, then test a different choke pair. Compare velocity 40 with 127.
4. Check ten section tiles, six macros, Voice Sleep and no Velocity tile. Change Sound and check knob labels. Tune steps are about 1/200 of the stored range; check whether the desired semitones are reachable. On slot 9, change Pitch Env and Pitch Decay independently, then save and reload. Sweep Drive, Filter and Squash. Check dry-kick ducking, tail length, silence and wake.
5. Run four Wood Blocks with moving filters and both effects, then add other instruments. Check the device CPU meter and listen for glitches. Save and reload edited parameters. Approve or reject the catalogue separately in the listening desk.
