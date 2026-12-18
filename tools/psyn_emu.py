#!/usr/bin/env python3
"""Loads a .psyn the way the Tracker CE firmware does and executes it.

Copyright (c) 2026 DRMS contributors. MIT License (see LICENSE).

This is a desktop stand-in for the device: the plugin's real Cortex-M7
machine code runs in the Unicorn CPU emulator, and this script plays the
firmware's part.

  * load() is a line-by-line transcription of readValidatedPsynHeader() and
    ensurePluginLoaded() in synth/source/synths/PsynLoader.cpp (tracker-ce
    24e7d401): same header checks, same image layout, same relocation tags,
    entry point called before the .init_array constructors.
  * The host side of the C ABI (PsynHostApi, psyn_plugin.h) is implemented in
    Python: arena allocator, patch accessors, metadata builder, sample slot.
  * The plugin is driven like InstrumentImpl / PsynVoiceWrapper drive it:
    create_metadata, create_voice, voice_set_patch, voice_on_param_change for
    every parameter, MIDI events, 128-sample render blocks, voice_is_active.

What the emulator traps:
  * any access to unmapped memory (a missed relocation, a wild pointer, a
    jump to address 0, a stack overflow);
  * any write to the sample (mapped read-only), any read of the guard areas
    directly before or after the sample or the output buffers;
  * any write into the plugin's own .text/.rodata;
  * calls to host callbacks an audio engine must not make from the audio
    path (file I/O, allocation during render).

It does NOT model: real timing, caches, the SD card, the firmware's UI, or
concurrency between the UI thread and the audio interrupt.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from unicorn import (Uc, UcError, UC_ARCH_ARM, UC_MODE_THUMB,
                         UC_MODE_MCLASS, UC_HOOK_CODE, UC_HOOK_BLOCK,
                         UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE,
                         UC_HOOK_MEM_UNMAPPED, UC_PROT_READ, UC_PROT_WRITE,
                         UC_PROT_EXEC, UC_PROT_ALL)
    from unicorn import arm_const as A
except ImportError:  # pragma: no cover
    sys.exit("psyn_emu.py needs the 'unicorn' package. Run: make test")

# Re-export the original API for existing scripts and probes.
from psyn_abi import (
    PSYN_MAGIC, PSYN_API_VERSION, FLAG_SAMPLE_SLOTS, FLAG_IDLE_SLEEP,
    FLAG_TICK_IDLE, FLAG_RANDOMIZE, HEADER_FORMAT, HEADER_SIZE,
    MIDI_NOTE_ON, MIDI_NOTE_OFF, MIDI_PITCH_BEND, HOST_API_FUNCTIONS,
    PLUGIN_API_FUNCTIONS, ARENA_SIZE, MAX_PRELOAD, SAMPLE_RATE,
    BLOCK_SIZE, ARENA_BASE, SAMPLE_BASE, SAMPLE_REGION,
    HOST_BASE, HOST_SIZE, STACK_BASE, STACK_SIZE,
    TRAMP_BASE, TRAMP_SIZE, RETURN_ADDRESS, PAGE,
    PluginFault, f2u, u2f
)
from psyn_loader import Header, Arena
from psyn_patch import VOICE_SLEEP, firmware_params, firmware_deserialize
from psyn_metadata import (
    GRID_TILES, MAX_SECTION_PARAMS, MAX_LIST_STRING, MAX_GRID_STRING,
    tile_labels, check_metadata
)
from psyn_audio import stats, read_wav_pcm, flatten, relative_difference, estimate_frequency
from psyn_machine import Machine
from psyn_checks import (
    Report, library_ranges, instructions_per_block, run_generic,
    run_self_test
)
from drms_verify import check_owners, run_drms


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("psyn", help="plugin under test (DRMS.psyn)")
    parser.add_argument("--baseline", action="append", default=[],
                        help="known-good .psyn to run first (repeatable)")
    parser.add_argument("--json", help="write measurements to this file")
    parser.add_argument("--map", help="linker map of the plugin (marks library code for the "
                        "instruction counter)")
    args = parser.parse_args()

    report = Report()
    print("Emulated device: Cortex-M7 (Thumb-2, FPv5), .psyn arena of %d bytes at 0x%08X"
          % (ARENA_SIZE, ARENA_BASE))

    if args.baseline:
        print("\n[0] Emulator baseline: engines that are known to work on the device")
        for path in args.baseline:
            try:
                run_generic(path, report)
            except PluginFault as e:
                report.fail("%s: %s" % (os.path.basename(path), e))

    try:
        if os.path.basename(args.psyn).upper().startswith("DRMS"):
            run_self_test(args.psyn, report)
            run_drms(args.psyn, report, args.json)
        else:
            run_generic(args.psyn, report)
    except PluginFault as e:
        report.fail("plugin fault: %s" % e)

    print("\n%s (%d failure%s)" % (
        "EMULATION CHECKS FAILED" if report.failures else "EMULATION CHECKS PASSED",
        report.failures, "" if report.failures == 1 else "s"))
    return 1 if report.failures else 0


if __name__ == "__main__":
    sys.exit(main())
