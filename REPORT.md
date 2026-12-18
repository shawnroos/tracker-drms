# DRMS 0.3.0 · Desktop verification

**Not tested on a Tracker. No listening approval yet.** This is an installable candidate for Tracker CE, not a hardware certification. All timings below are estimates for one plugin instance. No other synths were running.

## Binary and memory

Tracker CE revision `24e7d401c815c6336936ddaae8dbd4f7a5e30388`, GNU Arm Embedded 10.3-2021.10, Thumb-2 hard float. Exact sample rate: 44,100 Hz. Synth type 701, one firmware voice, four internal engines.

| Item | Bytes |
|---|---:|
| File, including 128-byte header and 913 relocation words | 297,004 |
| Code | 171,400 |
| Read-only data | 121,712 |
| Initialised data | 112 |
| Loaded image | 293,224 |
| BSS | 560 |
| Arena with metadata and voice alive | 407,392 |
| Peak arena, out of 1,966,080 | 407,808 (20.7%) |
| Audio stack high-water, limit 8,192 | 1,480 |

The image exceeds the largest factory example. Instead of using that example as an arbitrary ceiling, the loader check enforces the 25% arena budget, and the emulator checks actual peak use. Seven additional math symbols were checked against the sibling MACRO.elf. The static check accepts the SDK's aligned operator new and rejects surviving libc allocation functions. The emulator checks for audio-time allocation and host API violations.

## ARM instruction counts

The emulator counts MIDI, parameter callbacks and rendering together in each 128-sample block. Each test uses eight blocks, a strike in the first and fifth blocks, full Drive and Squash and active filters. Four-hit tests also change nine filters and nine character controls during playback. The last test changes all four voice models from vocal to wood block. Each row represents a source implementation, not every possible patch.

| Source | One mean | One max | Four mean | Four max |
|---|---:|---:|---:|---:|
| Analog kick | 90,241 | 96,696 | 213,947 | 226,249 |
| Analog snare | 95,766 | 104,144 | 232,868 | 248,058 |
| Square hat | 85,263 | 93,047 | 191,340 | 203,948 |
| Clap | 77,533 | 85,661 | 162,449 | 176,188 |
| Cowbell | 83,627 | 91,512 | 185,493 | 199,387 |
| Ring-modulated cymbal | 100,944 | 109,593 | 253,959 | 270,015 |
| FM | 118,406 | 127,063 | 323,876 | 339,572 |
| Vocal | 117,842 | 126,771 | 321,484 | 336,491 |
| Wood block | 127,827 | 137,087 | 361,623 | 376,927 |

A further 400 scenes cover all 100 recipes. Three bursts fill nine slot filter histories. The next busy block moves both knobs, pan and filter on every slot, plus master Squash. Each recipe runs with full sends, half sends, half sends with four more simultaneous note-ons, and the same busy scene with all nine pitch envelopes at +48 st / 100 ms. Organ Cut with full sends took 384,802 instructions. The maximum was **425,511** for Wood Block with half sends and simultaneous edits and notes. The busiest pitch-enabled block took 424,653. The 808 browser preview trigger and first render together took 103,252 instructions.

At two cycles per instruction the peak is 851,022 cycles, 48.9% of 1,741,497. The regression target is 50% (435,374.25 instructions), below the 60% ceiling (522,449.1). No model needed a concurrency cap. Setting DRMS_TEST_LIMIT to 10 made the emulator exit 1. The estimate does not simulate cache misses, other instruments or device scheduling. See `build/emu.json` after a build.

## What was checked

- The firmware routing spike sends 28 notes through one voice. Negative controls exercise the wrong voice count and the SDK held-note stack. Direct MIDI handling prevents key releases from firing held notes.
- Host ASan/UBSan tests cover every note number, repeated and overlapping hits, quietest stealing, recent-hit protection, queued hits, mutual and non-transitive chokes, velocity, pitch, clap timing, cowbell partials, knobs, live effects, dry isolation, compressor detection, silence and waking. The reference kick and hat stay within 3 dB through the tested Drive settings. The filter tests measure rejection on each side and exact bypass in the middle.
- The firmware loader checks the linked binary against the ELF, the header, relocations, callback rules and reference engines. The real ARM plugin supplies 131 parameters, nine 12-row slot sections, 23 Voice controls plus Voice Sleep and six macros. The emulator checks the golden metadata, changing Sound labels, 131 simultaneous parameter edits, a short patch, randomization, playback and note-off behaviour.
- Before the 0.1 ownership fix, a muted prior strike changed the next attack. With Wood Block, FM Zap and two vocal recipes, all 12 comparisons now match a fresh attack after reset, choke or stealing. A normal retrigger of the same owner can retain phase.
- Pitch Env and Pitch Decay occupy IDs 112–129. The SDK enum scanner stops at 127, so the plugin supplies the actual bound. ARM tests change depth and time separately on all nine slots, including IDs 128 and 129. At 1, 12 and 100 ms the native tests check the cubic contour and return to zero. Tests also measure a tom’s settled pitch, queued-hit latching, bypass and the 48-semitone extremes at both Tune limits on every recipe.
- In 0.2, all 500 original native dry hits and sweeps match 0.1 byte for byte. For the first 36 ARM audio blocks of each of 100 isolated hits with pitch off, 94 matched exactly and six differed by at most 2.98 × 10⁻⁸ full scale. Rubber Boot crossed a 16-bit rounding boundary. All 100 suggested bends changed the ARM output. All 32 prior patches keep their first 112 controls in the firmware replay; the extra envelope defaults off. The 808 demo matches exactly. The remaining 31 demos changed by less than 0.6 dB in total energy. The desk offers 100 suggested settings; the bank uses 196 bends in 288 slots. The 2 dB energy check applies to each suggested bend at home pitch, not arbitrary parameter combinations.
- All 100 names are unique. Each of the 19 types has at least three entries and distinct 32/64 pixel monochrome icons. Five-point sweeps measure energy duration, spectral centroid, flatness, pitch change and onset energy. Every adjacent quarter turn is checked as well as both halves and the full span. Of 800 adjacent intervals, 28 fall below 0.035 whole-hit distance but clear 0.035 on the log octave-band spectrum of the first 256 or 1,024 samples. These are flagged as `Listen:` by `make test`, not treated as perceptual proof. Dead axes, duplicate axes and plateaus at each quarter are negative controls. Sixteen corners per recipe check peak, finiteness and silence within ten seconds at normal Decay Scale. A listening pass must judge whether the differences are useful.
- Preview uses ID 130. With it off, MIDI 60 still plays a kick. With it on, only MIDI 60 enters the SDK held-note stack. Tracker routes release through `handlesNote`, so ignoring the stack for this key would lose button-up. ARM tests cover unrelated releases, disabling or changing the groove, reset, velocity zero, retrigger and one-pass completion. The default 808 groove starts with kick and hat; after an early release its output matches those two hits alone.
- The 32 preview patches differ from their normal versions only at ID 130. For every kit, the ARM preview triggered by a single MIDI 60 at velocity 100 matched the manually sequenced gallery performance sample for sample before the gallery fade. All 32 regular kit WAVs match 0.2 byte for byte. The firmware replay kept all existing plugin controls and left Preview off for all 32 archived patches from each of 0.1 and 0.2. Voice Sleep returns to On for old patches.
- The firmware nanopb decoder reads all 32 kits and 32 preview copies. The 808 equals Init, and all 422 factory reference patches round-trip byte for byte. Truncated and out-of-range controls fail. The loudest demo peaks at 0.463 (Foundry). The original ARM test patterns peak at 0.315 (808), 0.458 (909), 0.287 (606), 0.380 (Metal) and 0.420 (Texture).
- The listening desk has 632 verified WAVs. Browser checks covered playback time advancing, search, shortlist filtering, Escape and mobile layout. The release test checks the manifest, compares every archived byte, exercises install/update against a mock System card, runs the archived plugin and rejects five invalid bundles. Hidden .system installation is manual.
- The mutation harness rebuilds 35 separate host defects in scratch directories and corrupts four independent metadata fields. Compilation errors and unexpected test failures do not count. During development it found an ineffective recipe-selection assertion; the test now compares the actual snare samples.

## Differences from the plan

The kit bank expanded from five to 32 patches. The Tracker grid now uses the stock drum icons rather than nine generic gears. Slot numbers stay in full section and parameter names. The icons show the default roles, not dynamic recipe types. This was verified against the firmware's label rules in the emulator, not on a physical display.

The ABI is tested on ARM in Unicorn instead of a second C++ mock host. The catalogue measurements use NumPy on the sanitizer-built native renderer. The kit scans four owners rather than storing a second slot-to-engine index. The typed table in `src/drms_params.h` drives metadata, defaults, formatting, handlers and macros. The Python contract stays independent. Reusable seed recipes and compile-time variations replace 100 hand-expanded structs. Wood Block and the generators use their native damping or tails, not a redundant second decay. Drive uses calibrated shaper coefficients rather than a separate gain table. Trigger and pitch arrive together, so the original CV delay is disabled. See the [DSP patch log](third_party/mi/PATCHES.md).

The gallery uses the emulated kit patterns but native individual hits. Waveform checks do not establish subjective tone, smoothness of every filter transition, exact designed duration by ear, or keyboard feel. The CPU scenes sample models and automation, not an exhaustive proof over continuous controls. The download of the Mac toolchain archive was not tested from an empty cache.

## Five-minute device check

1. With the card backed up, install on a spare card for each model. Check boot, the DRMS name, all 32 patches, existing synths and a saved project's reload. In Load Patch → Previews, hold Preview on 808, release early, then scroll to Roller and Ghost Choir. Check the different tempos. Load the normal 808 and confirm the same button now plays one kick. Save a custom kit with Voice → Preview set and reload it.
2. Find MIDI 60, note the Tracker octave label, and play the nine slots and black-key aliases. Play a four-track chord and a fifth hit. Check for dropouts, lost attacks or clicks, including repeated hats and pitched toms.
3. Release a hat while holding a kick. Listen for an extra kick. Reverse the two hats on one step, then test a different choke pair. Compare velocity 40 with 127.
4. Check ten section tiles, six macros, Voice Sleep and no Velocity tile. Change Sound and check knob labels. Tune steps are about 1/200 of the stored range; check whether the desired semitones are reachable. On slot 9, change Pitch Env and Pitch Decay independently, then save and reload. Sweep Drive, Filter and Squash. Check dry-kick ducking, tail length, silence and wake.
5. Run four Wood Blocks with moving filters and both effects, then add other instruments. Check the device CPU meter and listen for glitches. Save and reload edited parameters. Approve or reject the catalogue separately in the listening desk.
