# DRMS verification

Pre-catalogue run, ARM emulator, 44.1 kHz, 128 samples per block. Each row includes the note events, cold start and a second strike in eight measured blocks. All slot filters, Drive and Squash enabled. Instruction counts are estimates, not on-device timings.

| Source | Mean | Maximum |
|---|---:|---:|
| Kick | 89877 | 96908 |
| Closed hat | 89803 | 97260 |
| Tom | 89820 | 96777 |
| Wood block | 134241 | 142676 |
| FM zap | 127175 | 135694 |
| Clap | 82304 | 89704 |
| Cowbell | 87902 | 95459 |
| Four kicks | 194521 | 204201 |
| Four wood blocks | 369621 | 385732 |

Limit: 522449.1 instructions (60% of 1,741,497 cycles at two cycles per instruction). Reducing DRMS_TEST_LIMIT to 10 made the check exit 1. Audio stack high-water 1,392 bytes; peak arena 372,384 bytes. No concurrency limits needed for these sources. The current binary's measurements are in build/emu.json after make check.

The loader check admits seven additional trigonometry and rounding symbols found in the sibling MACRO.elf. It accepts SDK aligned operator new as well as ordinary operator new and rejects surviving libc allocators. The image is larger than the factory examples, so the memory gate checks the actual arena budget, including a voice and metadata.
