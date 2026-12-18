"""Generic plugin checks and emulator negative controls.
Copyright (c) 2026 DRMS contributors. MIT License (see LICENSE).
"""
import os
import struct
import tempfile
from unicorn import UC_HOOK_BLOCK, UC_PROT_ALL
from psyn_abi import ARENA_SIZE, ARENA_BASE, HOST_BASE, HOST_SIZE, PluginFault
from psyn_audio import stats
from psyn_machine import Machine


class Report:
    def __init__(self):
        self.failures = 0
        self.lines = []

    def ok(self, text):
        print("  ok    " + text)

    def info(self, text):
        print("        " + text)

    def fail(self, text):
        self.failures += 1
        print("  FAIL  " + text)

    def check(self, condition, text, detail=""):
        if condition:
            self.ok(text)
        else:
            self.fail(text + (": " + detail if detail else ""))
        return condition


def library_ranges(map_path):
    """[(start, end, 'libc_nano.a(lib_a-memmove.o)')] for every piece of code
    the linker took from a library archive rather than from the plugin."""
    import re
    text = open(map_path, encoding="utf-8", errors="replace").read()
    text = text.split("Linker script and memory map")[-1]
    ranges = []
    pattern = re.compile(
        r"^\s*(\.text\S*)\s*\n?\s+0x([0-9a-f]+)\s+0x([0-9a-f]+)\s+(\S+\.a\([^)]+\))",
        re.M)
    for m in pattern.finditer(text):
        start, size = int(m.group(2), 16), int(m.group(3), 16)
        if size:
            ranges.append((start, start + size, os.path.basename(m.group(4))))
    return sorted(ranges)


def instructions_per_block(m, voices, blocks=8):
    m.instructions = 0
    m.count_instructions = True
    hook = m.uc.hook_add(UC_HOOK_BLOCK, m._on_block, begin=m.arena_base,
                         end=m.arena_base + ARENA_SIZE)
    m.uc.ctl_flush_tb()   # already-translated code has no hook yet
    for _ in range(blocks):
        for voice in voices:
            m.render(voice)
    m.uc.hook_del(hook)
    m.uc.ctl_flush_tb()
    m.count_instructions = False
    return m.instructions / blocks


def run_generic(path, report, arena_base=ARENA_BASE, blocks=60):
    """Load + metadata + one voice + one note. Works for any .psyn; used on
    the SDK's OXIDE and the factory engines as a known-good baseline for the
    emulator itself."""
    m = Machine(path, arena_base=arena_base)
    h = m.header
    meta = m.create_metadata()
    voice = m.create_voice(0)
    m.apply_defaults([voice])
    m.note_on(voice, 60, 100)
    rendered = [m.render(voice) for _ in range(blocks)]
    # A mono engine only writes the left buffer.
    st = stats(rendered, mono=(h.output_channels == 1))
    active = m.is_active(voice)
    m.note_off(voice, 60)
    m.destroy_voice(voice)
    name = os.path.basename(path)
    report.check(not m.violations and st["finite"],
                 "%-10s loads at 0x%08x and runs: %d params, relocs abs32=%d movw=%d movt=%d, "
                 "init_array=%d, C-4 for %d blocks rms=%.4f peak=%.4f active=%s"
                 % (name, m.image_base, len(meta["params"]), m.reloc_stats["abs32"],
                    m.reloc_stats["movw"], m.reloc_stats["movt"], h.init_array_count,
                    blocks, st["rms"], st["peak"], active),
                 "; ".join(m.violations[:3]))
    return m, st


def run_self_test(path, report):
    """The checks above are only worth something if they can fail."""
    print("\n[self-test] deliberately broken inputs must be caught")
    blob = bytearray(open(path, "rb").read())
    tmpdir = tempfile.TemporaryDirectory()
    tmp = os.path.join(tmpdir.name, "probe.psyn")

    def expect_fault(label, mutate=None, **kwargs):
        data = bytearray(blob)
        if mutate:
            mutate(data)
        with open(tmp, "wb") as f:
            f.write(data)
        try:
            m = Machine(tmp, **kwargs)
            m.create_metadata()
            v = m.create_voice(0)
            m.apply_defaults([v])
            m.note_on(v, 60, 100)
            for _ in range(4):
                m.render(v)
            caught = bool(m.violations)
            why = "; ".join(m.violations[:1])
        except PluginFault as e:
            caught = True
            why = str(e)
        report.check(caught, "%s -> caught (%s)" % (label, why[:110]))

    def bad_magic(d):
        d[0] ^= 0xFF

    def bad_version(d):
        d[4] = 2

    def truncate(d):
        del d[len(d) // 2:]

    def wrong_entry(d):
        struct.pack_into("<I", d, 0x50, struct.unpack_from("<I", d, 0x50)[0] + 0x400)

    expect_fault("bad magic", bad_magic)
    expect_fault("api_version 2", bad_version)
    expect_fault("file truncated to half", truncate)
    expect_fault("relocations not applied", apply_relocations=False)
    expect_fault("entry_offset moved by 0x400", wrong_entry)
    tmpdir.cleanup()

    # A sample read one frame too far must trip the guard.
    m = Machine(path)
    pcm = b"\x10\x00" * 64
    m.set_sample(pcm, guard="after")
    m.uc.mem_write(m.scratch, b"\0" * 8)
    hits = len(m.violations)
    # Execute `ldrsh r0, [r0, #0]; bx lr` on the last word + 2 (unmapped) and
    # on the guard area before the data.
    code = m.host_alloc(8)
    m.uc.mem_write(code, bytes.fromhex("b0f90000") + b"\x70\x47")
    m.uc.mem_protect(HOST_BASE, HOST_SIZE, UC_PROT_ALL)
    m.call(code, [m.sample["addr"] - 2])
    report.check(len(m.violations) == hits + 1,
                 "a read 1 word before the sample -> caught by the guard hook")
    try:
        m.call(code, [m.sample["addr"] + len(pcm)])
        caught = False
    except PluginFault:
        caught = True
    report.check(caught, "a read 1 word after the sample -> caught (unmapped page)")
