# DRMS 0.1.0 · Desktop verification

**Not tested on a Tracker. No listening approval yet.** This is an installable candidate for Tracker CE, not a hardware certification. All timings below are estimates for one plugin instance. No other synths were running.

## Binary and memory

Tracker CE revision `24e7d401c815c6336936ddaae8dbd4f7a5e30388`, GNU Arm Embedded 10.3-2021.10, Thumb-2 hard float. Exact sample rate: 44,100 Hz. Synth type 701, one firmware voice, four internal engines.

| Item | Bytes |
|---|---:|
| File, including 128-byte header and 740 relocation words | 281,560 |
| Code | 163,448 |
| Read-only data | 114,912 |
| Initialised data | 112 |
| Loaded image | 278,472 |
| BSS | 480 |
| Arena with metadata and voice alive | 391,680 |
| Peak arena, out of 1,966,080 | 392,096 (19.9%) |
| Audio stack high-water, limit 8,192 | 1,392 |

The image exceeds the largest factory example. Instead of using that example as an arbitrary ceiling, the loader check enforces the 25% arena budget, and the emulator checks actual peak use. Seven additional math symbols were checked against the sibling MACRO.elf. The static check accepts the SDK's aligned operator new and rejects surviving libc allocation functions. The emulator checks for audio-time allocation and host API violations.

## ARM instruction counts

The emulator counts the MIDI burst plus render in each 128-sample block. Each test uses eight blocks, a strike in the first and fifth blocks, full Drive and Squash and active filters. Four-hit tests also change nine filters and nine character controls during playback. The last test changes all four voice models from vocal to wood block. Each row represents a source implementation, not every possible patch.

| Source | One mean | One max | Four mean | Four max |
|---|---:|---:|---:|---:|
| Analog kick / tom | 91,084 | 97,937 | 228,833 | 248,087 |
| Analog snare | 101,287 | 109,315 | 265,705 | 288,891 |
| Square hat | 90,982 | 98,459 | 225,200 | 246,931 |
| Clap | 83,057 | 90,936 | 195,063 | 216,627 |
| Cowbell | 89,186 | 96,753 | 218,237 | 240,151 |
| Ring-modulated cymbal | 106,562 | 114,922 | 287,850 | 313,015 |
| FM | 128,238 | 136,573 | 373,727 | 398,228 |
| Vocal | 127,582 | 136,052 | 371,570 | 394,771 |
| Wood block | 135,481 | 144,121 | 402,633 | **426,249** |

At two cycles per instruction the largest observed block uses 852,498 cycles, 49.0% of 1,741,497. The gate is 60% (522,449.1 instructions). No model needed a concurrency cap. Setting DRMS_TEST_LIMIT to 10 made the emulator exit 1. The estimate does not simulate cache misses, other instruments or device scheduling. See `build/emu.json` after a build.

## What was checked

- The firmware routing spike sends 28 notes through one voice. Negative controls exercise the wrong voice count and the SDK held-note stack. Direct MIDI handling prevents key releases from firing held notes.
- Host ASan/UBSan tests cover every note number, repeated and overlapping hits, quietest stealing, recent-hit protection, queued hits, mutual and non-transitive chokes, velocity, pitch, clap timing, cowbell partials, knobs, live effects, dry isolation, compressor detection, silence and waking. The reference kick and hat stay within 3 dB through the tested Drive settings. The filter tests measure rejection on each side and exact bypass in the middle.
- The firmware loader checks the linked binary against the ELF, the header, relocations, callback rules and reference engines. The real ARM plugin supplies 112 parameters, nine 10-row slot sections, 22 Voice controls plus Voice Sleep and six macros. The emulator checks the golden metadata, changing Sound labels, 112 simultaneous parameter edits, a short patch, randomization, playback and note-off behaviour.
- All 100 names are unique. Each of the 19 types has at least three entries and distinct 32/64 pixel monochrome icons. Five-point sweeps measure energy duration, spectral centroid, flatness, pitch change and onset energy. Dead and duplicate axes are negative controls. Sixteen corners per recipe check peak, finiteness and silence within ten seconds at normal Decay Scale. A listening pass must judge whether the differences are useful.
- The firmware nanopb decoder reads all 32 kits. The 808 equals Init, and all 422 factory reference patches round-trip byte for byte. Truncated and out-of-range controls fail. The loudest demo peaks at 0.455 (Foundry). The original ARM test patterns peak at 0.312 (808), 0.393 (909), 0.277 (606), 0.380 (Metal) and 0.420 (Texture).
- The listening desk has 532 verified WAVs. Browser checks covered playback time advancing, search, shortlist filtering, Escape and mobile layout. The release test checks the manifest, compares every archived byte, exercises install/update against a mock System card, runs the archived plugin and rejects four invalid bundles. Hidden .system installation is manual.
- The mutation harness rebuilds 32 separate host defects in scratch directories and corrupts four independent metadata fields. Compilation errors and unexpected test failures do not count. During development it found an ineffective recipe-selection assertion; the test now compares the actual snare samples.

## Differences from the plan

The kit bank expanded from five to 32 patches. The Tracker grid now uses the stock drum icons rather than nine generic gears. Slot numbers stay in full section and parameter names. The icons show the default roles, not dynamic recipe types. This was verified against the firmware's label rules in the emulator, not on a physical display.

The ABI is tested on ARM in Unicorn instead of a second C++ mock host. The catalogue measurements use NumPy on the sanitizer-built native renderer. The kit scans four owners rather than storing a second slot-to-engine index. Normalized axes and defaults live with the SDK glue and an independent Python contract. Reusable seed recipes and compile-time variations replace 100 hand-expanded structs. Wood Block and the generators use their native damping or tails, not a redundant second decay. Drive uses calibrated shaper coefficients rather than a separate gain table. Trigger and pitch arrive together, so the original CV delay is disabled. See the [DSP patch log](third_party/mi/PATCHES.md).

The gallery uses the emulated kit patterns but native individual hits. Waveform checks do not establish subjective tone, smoothness of every filter transition, exact designed duration by ear, or keyboard feel. The CPU scenes sample models and automation, not an exhaustive proof over continuous controls. The download of the Mac toolchain archive was not tested from an empty cache.

## Five-minute device check

1. With the card backed up, install on a spare card for each model. Check boot, the DRMS name, all 32 patches, existing synths and a saved project's reload.
2. Find MIDI 60, note the Tracker octave label, and play the nine slots and black-key aliases. Play a four-track chord and a fifth hit. Check for dropouts, lost attacks or clicks, including repeated hats and pitched toms.
3. Release a hat while holding a kick. Listen for an extra kick. Reverse the two hats on one step, then test a different choke pair. Compare velocity 40 with 127.
4. Check ten section tiles, six macros, Voice Sleep and no Velocity tile. Change Sound and check knob labels. Tune steps are about 1/200 of the stored range; check whether the desired semitones are reachable. Sweep Drive, Filter and Squash. Check dry-kick ducking, tail length, silence and wake.
5. Run four Wood Blocks with moving filters and both effects, then add other instruments. Check the device CPU meter and listen for glitches. Save and reload edited parameters. Approve or reject the catalogue separately in the listening desk.
