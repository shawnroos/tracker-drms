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
import json
import math
import os
import struct
import sys
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from unicorn import (Uc, UcError, UC_ARCH_ARM, UC_MODE_THUMB,
                         UC_MODE_MCLASS, UC_HOOK_CODE, UC_HOOK_BLOCK,
                         UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE,
                         UC_HOOK_MEM_UNMAPPED, UC_PROT_READ, UC_PROT_WRITE,
                         UC_PROT_EXEC, UC_PROT_ALL)
    from unicorn import arm_const as A
except ImportError:  # pragma: no cover
    sys.exit("psyn_emu.py needs the 'unicorn' package. Run: make emu-deps")

# ---- psyn_plugin.h ---------------------------------------------------------
PSYN_MAGIC = 0x4E595350
PSYN_API_VERSION = 1
FLAG_SAMPLE_SLOTS = 0x0001
FLAG_IDLE_SLEEP = 0x0002
FLAG_TICK_IDLE = 0x0004
FLAG_RANDOMIZE = 0x0008
HEADER_FORMAT = "<IHHHH8s24s16sBBBBIIIIIIII8I"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)
assert HEADER_SIZE == 128

MIDI_NOTE_ON = 4
MIDI_NOTE_OFF = 5
MIDI_PITCH_BEND = 8

HOST_API_FUNCTIONS = [
    "slot_alloc", "slot_free",
    "patch_get_param_value", "patch_get_param_final_value",
    "patch_set_param_value", "patch_get_sample",
    "meta_set_info", "meta_set_param_count", "meta_set_param",
    "meta_add_sample_slot", "meta_add_flat_section", "meta_add_33_section",
    "meta_add_33_subsection", "meta_set_default_macro",
    "read_file", "write_file", "load_wav_file", "free_wav_file",
]
PLUGIN_API_FUNCTIONS = [
    "create_metadata", "format_param", "create_voice", "destroy_voice",
    "voice_set_patch", "voice_on_midi_event", "voice_on_param_change",
    "voice_render_audio", "voice_render_post_process", "voice_render_graph",
    "voice_is_active", "voice_handles_note", "voice_handles_any_note",
    "voice_get_last_note", "voice_get_current_velocity",
    "voice_clear_previous_notes", "voice_reset",
    "voice_tick_idle", "randomize_patch",
]

# ---- firmware constants ----------------------------------------------------
ARENA_SIZE = 3 * 640 * 1024       # PsynLoader::kArenaSize
MAX_PRELOAD = 1024 * 1024         # PsynLoader::kMaxPreloadBytes
SAMPLE_RATE = 44100.0             # kAudioSampleRate
BLOCK_SIZE = 128                  # kAudioBufferSize

# ---- emulated memory map ---------------------------------------------------
ARENA_BASE = 0x80000000           # external SDRAM, as on the i.MX RT
SAMPLE_BASE = 0x80400000          # sample pool (also SDRAM)
SAMPLE_REGION = 0x00800000
HOST_BASE = 0x20200000            # host-owned RAM (API table, buffers)
HOST_SIZE = 0x00040000
STACK_BASE = 0x20000000
STACK_SIZE = 0x00008000           # 32 KB
TRAMP_BASE = 0x00100000           # host callbacks ("firmware flash")
TRAMP_SIZE = 0x1000
RETURN_ADDRESS = TRAMP_BASE + 0x800
PAGE = 0x1000


class PluginFault(Exception):
    pass


class Header:
    def __init__(self, blob):
        if len(blob) < HEADER_SIZE:
            raise PluginFault("file shorter than the 128-byte header")
        f = struct.unpack_from(HEADER_FORMAT, blob, 0)
        (self.magic, self.api_version, self.flags, self.type_id_wave,
         self.type_id_play_tracker) = f[0:5]
        self.code_name = f[5].split(b"\0")[0].decode("ascii", "replace")
        self.display_name = f[6].split(b"\0")[0].decode("ascii", "replace")
        self.patch_folder = f[7].split(b"\0")[0].decode("ascii", "replace")
        (self.default_voices, self.max_voices, self.output_channels,
         self.renders_aux_sends) = f[8:12]
        (self.code_size, self.rodata_size, self.data_size, self.bss_size,
         self.entry_offset, self.init_array_offset, self.init_array_count,
         self.reloc_count) = f[12:20]
        self.reserved = f[20:28]

    @property
    def loaded_size(self):
        return self.code_size + self.rodata_size + self.data_size

    @property
    def total_mem_size(self):
        return self.loaded_size + self.bss_size


class Arena:
    """PsynLoader's ArenaAllocator: 32-byte block headers, 32-byte aligned
    payloads, first fit, zero-filled on alloc."""

    def __init__(self, uc, base, size):
        self.uc = uc
        self.base = base
        self.size = size
        self.blocks = {}      # payload address -> payload size
        self.free_list = [(base, size)]
        self.alloc_calls = 0
        self.free_calls = 0
        self.peak = 0

    def used(self):
        return sum(s + 32 for s in self.blocks.values())

    def alloc(self, size):
        if size == 0:
            return 0
        self.alloc_calls += 1
        aligned = (size + 31) & ~31
        need = aligned + 32
        for i, (addr, length) in enumerate(self.free_list):
            if length >= need:
                payload = addr + 32
                rest = length - need
                if rest > 0:
                    self.free_list[i] = (addr + need, rest)
                else:
                    del self.free_list[i]
                self.blocks[payload] = aligned
                self.uc.mem_write(payload, b"\0" * aligned)
                self.peak = max(self.peak, self.used())
                return payload
        return 0

    def free(self, payload):
        if payload == 0:
            return
        self.free_calls += 1
        size = self.blocks.pop(payload, None)
        if size is None:
            raise PluginFault("slot_free(0x%08x): not an allocated block" % payload)
        self.free_list.append((payload - 32, size + 32))
        self.free_list.sort()
        merged = []
        for addr, length in self.free_list:
            if merged and merged[-1][0] + merged[-1][1] == addr:
                merged[-1] = (merged[-1][0], merged[-1][1] + length)
            else:
                merged.append((addr, length))
        self.free_list = merged


def f2u(value):
    return struct.unpack("<I", struct.pack("<f", value))[0]


def u2f(value):
    return struct.unpack("<f", struct.pack("<I", value & 0xFFFFFFFF))[0]


class Machine:
    """One emulated device with one loaded plugin."""

    def __init__(self, path, arena_base=ARENA_BASE, apply_relocations=True,
                 verbose=False, pre_alloc=0):
        self.path = path
        self.verbose = verbose
        self.blob = open(path, "rb").read()
        self.header = Header(self.blob)
        self.violations = []
        self.forbidden_calls = []
        self.metadata = None
        self.patch_values = {}
        self.patch_sets = []
        self.sample = None
        self.sample_reads_ok = True
        self.count_instructions = False
        self.instructions = 0
        self.block_cache = {}
        self.coverage = None          # {call name: set of executed block offsets}
        self.audio_call = None
        self.audio_context = False    # inside a call the audio interrupt makes

        uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        uc.ctl_set_cpu_model(A.UC_CPU_ARM_CORTEX_M7)
        self.uc = uc
        uc.mem_map(arena_base, (ARENA_SIZE + PAGE - 1) & ~(PAGE - 1), UC_PROT_ALL)
        uc.mem_map(HOST_BASE, HOST_SIZE, UC_PROT_READ | UC_PROT_WRITE)
        uc.mem_map(STACK_BASE, STACK_SIZE, UC_PROT_READ | UC_PROT_WRITE)
        uc.mem_map(TRAMP_BASE, TRAMP_SIZE, UC_PROT_READ | UC_PROT_EXEC)
        uc.mem_write(STACK_BASE, b"\xA5" * STACK_SIZE)
        # Enable the FPU (CPACR CP10/CP11 full access), as the firmware does.
        uc.reg_write(A.UC_ARM_REG_C1_C0_2,
                     uc.reg_read(A.UC_ARM_REG_C1_C0_2) | (0xF << 20))

        self.arena = Arena(uc, arena_base, ARENA_SIZE)
        self.host_cursor = HOST_BASE + 0x100
        self.sample_mapping = None

        # Host callback trampolines: `bx lr` every 16 bytes.
        for i in range(len(HOST_API_FUNCTIONS)):
            uc.mem_write(TRAMP_BASE + 16 * i, b"\x70\x47")
        uc.mem_write(RETURN_ADDRESS, b"\x70\x47")
        uc.hook_add(UC_HOOK_CODE, self._on_trampoline, begin=TRAMP_BASE,
                    end=TRAMP_BASE + 16 * len(HOST_API_FUNCTIONS))
        uc.hook_add(UC_HOOK_MEM_UNMAPPED, self._on_unmapped)
        self.arena_base = arena_base
        self._sample_hook = None
        self.api_tick_idle_raw = 0

        # PsynHostApi table.
        self.host_api = self.host_alloc(12 + 4 * len(HOST_API_FUNCTIONS))
        table = struct.pack("<IfI", PSYN_API_VERSION, SAMPLE_RATE, BLOCK_SIZE)
        for i in range(len(HOST_API_FUNCTIONS)):
            table += struct.pack("<I", (TRAMP_BASE + 16 * i) | 1)
        uc.mem_write(self.host_api, table)

        self.host_patch = self.host_alloc(64)      # opaque tokens
        self.meta_builder = self.host_alloc(64)
        self.ctx = self.host_alloc(8)
        uc.mem_write(self.ctx, struct.pack("<ff", 120.0, 2.0))
        self.event = self.host_alloc(8)
        self.scratch = self.host_alloc(256)
        # Output buffers end exactly at the end of a page followed by an
        # unmapped page, so writing sample 129 faults.
        self.out_page = HOST_BASE + HOST_SIZE + PAGE
        uc.mem_map(self.out_page, 2 * PAGE, UC_PROT_READ | UC_PROT_WRITE)
        self.out_l = self.out_page + PAGE - 4 * BLOCK_SIZE
        self.out_r = self.out_page + 2 * PAGE - 4 * BLOCK_SIZE
        uc.hook_add(UC_HOOK_MEM_WRITE, self._on_out_guard_write,
                    begin=self.out_page, end=self.out_l - 1)
        uc.hook_add(UC_HOOK_MEM_WRITE, self._on_out_guard_write,
                    begin=self.out_page + PAGE, end=self.out_r - 1)

        self.api = {}
        self.image_base = 0
        if pre_alloc:
            # Something else already lives in the arena: the image lands at
            # a different offset.
            self.arena.alloc(pre_alloc)
        self.load(apply_relocations)

    # ---- memory helpers ----------------------------------------------------
    def host_alloc(self, size):
        addr = self.host_cursor
        self.host_cursor = (addr + size + 7) & ~7
        if self.host_cursor > HOST_BASE + HOST_SIZE:
            raise PluginFault("host scratch region exhausted")
        return addr

    def read_cstr(self, addr, limit=256):
        if addr == 0:
            return None
        out = bytearray()
        while len(out) < limit:
            b = self.uc.mem_read(addr + len(out), 1)[0]
            if b == 0:
                break
            out.append(b)
        return out.decode("ascii", "replace")

    def u32(self, addr):
        return struct.unpack("<I", self.uc.mem_read(addr, 4))[0]

    # ---- hooks -------------------------------------------------------------
    def _on_unmapped(self, uc, access, address, size, value, user):
        pc = uc.reg_read(A.UC_ARM_REG_PC)
        self.violations.append(
            "unmapped memory access at 0x%08x (size %d) from pc=0x%08x "
            "(image offset 0x%x)" % (address, size, pc, pc - self.image_base))
        return False

    def _on_block(self, uc, address, size, user):
        if self.coverage is not None and self.audio_context:
            self.coverage.setdefault(self.audio_call, set()).add(address - self.image_base)
        if not self.count_instructions:
            return
        n = self.block_cache.get((address, size))
        if n is None:
            code = uc.mem_read(address, size)
            n = 0
            i = 0
            while i + 1 < len(code):
                hw = code[i] | (code[i + 1] << 8)
                i += 4 if (hw & 0xF800) in (0xE800, 0xF000, 0xF800) else 2
                n += 1
            self.block_cache[(address, size)] = n
        self.instructions += n

    def _on_out_guard_write(self, uc, access, address, size, value, user):
        self.violations.append(
            "write before an output buffer at 0x%08x" % address)

    def _on_sample_guard(self, uc, access, address, size, value, user):
        self.violations.append(
            "out-of-bounds sample read at 0x%08x (sample is 0x%08x..0x%08x)"
            % (address, self.sample["addr"],
               self.sample["addr"] + 2 * self.sample["words"]))

    def _on_text_write(self, uc, access, address, size, value, user):
        self.violations.append(
            "write into .text/.rodata at image offset 0x%x"
            % (address - self.image_base))

    def _on_trampoline(self, uc, address, size, user):
        index = (address - TRAMP_BASE) // 16
        if (address - TRAMP_BASE) % 16 != 0 or index >= len(HOST_API_FUNCTIONS):
            return
        name = HOST_API_FUNCTIONS[index]
        r = [uc.reg_read(reg) for reg in
             (A.UC_ARM_REG_R0, A.UC_ARM_REG_R1, A.UC_ARM_REG_R2, A.UC_ARM_REG_R3)]
        sp = uc.reg_read(A.UC_ARM_REG_SP)
        result = getattr(self, "_host_" + name)(r, sp)
        if result is not None:
            uc.reg_write(A.UC_ARM_REG_R0, result & 0xFFFFFFFF)

    # ---- PsynHostApi implementation ----------------------------------------
    def _host_slot_alloc(self, r, sp):
        if self.audio_context:
            self.forbidden_calls.append("slot_alloc(%d) on the audio path" % r[0])
        addr = self.arena.alloc(r[0])
        return addr

    def _host_slot_free(self, r, sp):
        if self.audio_context:
            self.forbidden_calls.append("slot_free on the audio path")
        self.arena.free(r[0])
        return None

    def _get_param(self, r):
        if r[0] == 0 or r[2] == 0 or r[1] >= 0x80000000:
            return 0
        value = self.patch_values.get(r[1])
        if value is None:
            return 0
        self.uc.mem_write(r[2], struct.pack("<f", value))
        return 1

    def _host_patch_get_param_value(self, r, sp):
        return self._get_param(r)

    def _host_patch_get_param_final_value(self, r, sp):
        return self._get_param(r)

    def _host_patch_set_param_value(self, r, sp):
        value = u2f(self.uc.reg_read(A.UC_ARM_REG_S0))
        self.patch_sets.append((r[1], bool(r[2] & 0xFF), value, r[3]))
        if r[2] & 0xFF:
            self.patch_values[r[1]] = value
        return None

    def _host_patch_get_sample(self, r, sp):
        # hostPatchGetSample(): false when the slot is empty.
        if r[0] == 0 or r[2] == 0 or r[1] != 0 or self.sample is None:
            return 0
        s = self.sample
        ready = (1 if s["ready"] else 0)
        if s["ready"]:
            ready |= (max(1, min(127, s["base_pitch"])) & 0x7F) << 1
        self.uc.mem_write(r[2], struct.pack(
            "<IIBBHI", s["addr"], s["words"], s["channels"], ready, 0, s["rate"]))
        return 1

    def _host_meta_set_info(self, r, sp):
        max_voices = struct.unpack("<i", self.uc.mem_read(sp, 4))[0]
        self.metadata["info"] = {
            "output_channels": r[1], "macros_affect_cc": bool(r[2] & 0xFF),
            "renders_aux_sends": bool(r[3] & 0xFF), "max_voices": max_voices}
        return None

    def _host_meta_set_param_count(self, r, sp):
        self.metadata["param_count"] = r[1]
        return None

    def _host_meta_set_param(self, r, sp):
        raw = self.uc.mem_read(r[2], 24)
        (name, default, lo, hi, has_default, curve, macro_op, is_enum, midi_cc,
         invalidates, _reserved) = struct.unpack("<IfffBBBBBBH", raw)
        self.metadata["params"][r[1]] = {
            "name": self.read_cstr(name), "default": default if has_default else None,
            "min": lo, "max": hi, "curve": curve, "macro_op": macro_op,
            "is_enum": bool(is_enum), "midi_cc": None if midi_cc == 0xFF else midi_cc,
            "invalidates_metadata": bool(invalidates)}
        return None

    def _host_meta_add_sample_slot(self, r, sp):
        name, path, kind, section, subsection, _ = struct.unpack(
            "<IIBBBB", self.uc.mem_read(r[1], 12))
        self.metadata["sample_slots"].append({
            "name": self.read_cstr(name), "default_path": self.read_cstr(path),
            "type": kind, "section": section, "subsection": subsection})
        return None

    def _elements(self, addr, count):
        out = []
        for i in range(max(0, count)):
            kind, _res, ident = struct.unpack("<BBh", self.uc.mem_read(addr + 4 * i, 4))
            out.append((kind, ident))
        return out

    def _host_meta_add_flat_section(self, r, sp):
        count = struct.unpack("<i", self.uc.mem_read(sp, 4))[0]
        self.metadata["flat"].append({
            "name": self.read_cstr(r[1]), "short": self.read_cstr(r[2]),
            "elements": self._elements(r[3], count)})
        return None

    def _host_meta_add_33_section(self, r, sp):
        count = struct.unpack("<i", self.uc.mem_read(sp, 4))[0]
        self.metadata["l33"].append({
            "name": self.read_cstr(r[1]), "short": self.read_cstr(r[2]),
            "elements": self._elements(r[3], count), "subsections": []})
        return len(self.metadata["l33"]) - 1

    def _host_meta_add_33_subsection(self, r, sp):
        count = struct.unpack("<i", self.uc.mem_read(sp, 4))[0]
        index = struct.unpack("<i", struct.pack("<I", r[1]))[0]
        if 0 <= index < len(self.metadata["l33"]):
            self.metadata["l33"][index]["subsections"].append({
                "name": self.read_cstr(r[2]),
                "elements": self._elements(r[3], count)})
        return None

    def _host_meta_set_default_macro(self, r, sp):
        raw = self.uc.mem_read(r[2], 72)
        name, bipolar, count, _ = struct.unpack_from("<IBBH", raw, 0)
        mods = []
        for i in range(min(count, 8)):
            param_id, _r, amount = struct.unpack_from("<hHf", raw, 8 + 8 * i)
            mods.append((param_id, amount))
        self.metadata["macros"][r[1]] = {
            "name": self.read_cstr(name), "bipolar": bool(bipolar), "modifiers": mods}
        return None

    def _host_read_file(self, r, sp):
        self.forbidden_calls.append("read_file(%r)" % self.read_cstr(r[0]))
        return 0xFFFFFFFF

    def _host_write_file(self, r, sp):
        self.forbidden_calls.append("write_file(%r)" % self.read_cstr(r[0]))
        return 0xFFFFFFFF

    def _host_load_wav_file(self, r, sp):
        self.forbidden_calls.append("load_wav_file(%r)" % self.read_cstr(r[0]))
        return 0

    def _host_free_wav_file(self, r, sp):
        self.forbidden_calls.append("free_wav_file")
        return None

    # ---- calling into the plugin -------------------------------------------
    def call(self, address, ints=(), floats=(), stack=()):
        uc = self.uc
        regs = (A.UC_ARM_REG_R0, A.UC_ARM_REG_R1, A.UC_ARM_REG_R2, A.UC_ARM_REG_R3)
        ints = list(ints)
        stack = ints[4:] + list(stack)
        for i in range(4):
            uc.reg_write(regs[i], (ints[i] if i < len(ints) else 0) & 0xFFFFFFFF)
        for i, value in enumerate(floats):
            uc.reg_write(A.UC_ARM_REG_S0 + i, f2u(value))
        sp = (STACK_BASE + STACK_SIZE - 16 - 4 * len(stack)) & ~7
        for i, value in enumerate(stack):
            uc.mem_write(sp + 4 * i, struct.pack("<I", value & 0xFFFFFFFF))
        uc.reg_write(A.UC_ARM_REG_SP, sp)
        uc.reg_write(A.UC_ARM_REG_LR, RETURN_ADDRESS | 1)
        try:
            uc.emu_start(address | 1, RETURN_ADDRESS, timeout=60 * 1000 * 1000)
        except UcError as e:
            pc = uc.reg_read(A.UC_ARM_REG_PC)
            detail = "; ".join(self.violations[-3:])
            raise PluginFault("CPU fault: %s at pc=0x%08x (image offset 0x%x). %s"
                              % (e, pc, pc - self.image_base, detail))
        if uc.reg_read(A.UC_ARM_REG_PC) != RETURN_ADDRESS:
            raise PluginFault("call did not return (pc=0x%08x)"
                              % uc.reg_read(A.UC_ARM_REG_PC))
        return uc.reg_read(A.UC_ARM_REG_R0)

    def plugin(self, name, ints=(), floats=(), stack=()):
        address = self.api.get(name, 0)
        if address == 0:
            raise PluginFault("plugin does not provide %s" % name)
        return self.call(address, ints, floats, stack)

    # ---- PsynLoader ---------------------------------------------------------
    def load(self, apply_relocations=True):
        h = self.header
        # readValidatedPsynHeader()
        if h.magic != PSYN_MAGIC:
            raise PluginFault("rejected: bad magic 0x%08x" % h.magic)
        if h.api_version != PSYN_API_VERSION:
            raise PluginFault("rejected: api_version %d" % h.api_version)
        if h.code_size == 0:
            raise PluginFault("rejected: code_size == 0")
        # ensurePluginLoaded()
        loaded = h.loaded_size
        total = h.total_mem_size
        if loaded == 0 or total > ARENA_SIZE:
            raise PluginFault("rejected: image of %d bytes exceeds the arena" % total)
        image_base = self.arena.alloc(total)
        if image_base == 0:
            raise PluginFault("rejected: arena allocation failed")
        payload = self.blob[HEADER_SIZE:HEADER_SIZE + loaded]
        if len(payload) != loaded:
            raise PluginFault("rejected: file truncated (image)")
        self.uc.mem_write(image_base, payload)
        self.uc.mem_write(image_base + loaded, b"\0" * h.bss_size)
        self.image_base = image_base

        reloc_blob = self.blob[HEADER_SIZE + loaded:
                               HEADER_SIZE + loaded + 4 * h.reloc_count]
        if len(reloc_blob) != 4 * h.reloc_count:
            raise PluginFault("rejected: file truncated (relocations)")
        words = list(struct.unpack("<%dI" % h.reloc_count, reloc_blob))
        self.reloc_stats = {"abs32": 0, "movw": 0, "movt": 0, "skipped": 0}
        i = 0
        while i < len(words) and apply_relocations:
            word = words[i]
            i += 1
            tag = word & 0xC0000000
            offset = word & 0x3FFFFFFF
            if tag == 0:
                if offset + 4 <= loaded:
                    value = self.u32(image_base + offset)
                    value = (value + image_base) & 0xFFFFFFFF
                    self.uc.mem_write(image_base + offset, struct.pack("<I", value))
                    self.reloc_stats["abs32"] += 1
                else:
                    self.reloc_stats["skipped"] += 1
            elif tag in (0x40000000, 0x80000000):
                if i >= len(words):
                    raise PluginFault("rejected: MOVW/MOVT without target word")
                sym_offset = words[i]
                i += 1
                if offset + 4 <= loaded:
                    target = (sym_offset + image_base) & 0xFFFFFFFF
                    imm16 = (target & 0xFFFF) if tag == 0x40000000 else (target >> 16)
                    self._patch_movw_movt(image_base + offset, imm16)
                    self.reloc_stats["movw" if tag == 0x40000000 else "movt"] += 1
                else:
                    self.reloc_stats["skipped"] += 1
            else:
                # The loader silently ignores tag 0xC0000000.
                self.reloc_stats["skipped"] += 1

        # The firmware never writes to the code afterwards; neither may the plugin.
        self.uc.hook_add(UC_HOOK_MEM_WRITE, self._on_text_write, begin=image_base,
                         end=image_base + h.code_size + h.rodata_size - 1)

        # entryFn = (base + entry_offset) | 1, called BEFORE the constructors.
        api_ptr = self.call(image_base + h.entry_offset, [self.host_api])
        if api_ptr == 0:
            raise PluginFault("rejected: psyn_plugin_entry returned NULL")
        if not (image_base <= api_ptr < image_base + total):
            raise PluginFault("psyn_plugin_entry returned a pointer outside the image")

        self.init_array = []
        if (h.init_array_count > 0 and
                h.init_array_offset + h.init_array_count * 4 <= loaded):
            for k in range(h.init_array_count):
                fn = self.u32(image_base + h.init_array_offset + 4 * k)
                self.init_array.append(fn)
                if fn != 0:
                    self.call(fn)

        # PsynPluginApi: the two optional trailing entries exist only when
        # the matching header flag is set.
        count = 17
        if h.flags & FLAG_TICK_IDLE or h.flags & FLAG_RANDOMIZE:
            count = 19
        for k, name in enumerate(PLUGIN_API_FUNCTIONS[:count]):
            self.api[name] = self.u32(api_ptr + 4 * k)
        if not (h.flags & FLAG_TICK_IDLE):
            self.api_tick_idle_raw = self.api.get("voice_tick_idle", 0)
            self.api["voice_tick_idle"] = 0
        if not (h.flags & FLAG_RANDOMIZE):
            self.api["randomize_patch"] = 0
        for name, address in self.api.items():
            if address and not (image_base <= (address & ~1) < image_base + h.code_size):
                raise PluginFault("%s points outside .text: 0x%08x" % (name, address))
            if address and not (address & 1):
                raise PluginFault("%s lacks the Thumb bit: 0x%08x" % (name, address))

    def _patch_movw_movt(self, addr, imm16):
        hw1, hw2 = struct.unpack("<HH", self.uc.mem_read(addr, 4))
        imm4 = (imm16 >> 12) & 0xF
        i_bit = (imm16 >> 11) & 1
        imm3 = (imm16 >> 8) & 7
        imm8 = imm16 & 0xFF
        hw1 = (hw1 & ~0x040F & 0xFFFF) | (i_bit << 10) | imm4
        hw2 = (hw2 & ~0x70FF & 0xFFFF) | (imm3 << 12) | imm8
        self.uc.mem_write(addr, struct.pack("<HH", hw1, hw2))

    # ---- firmware-style operations -----------------------------------------
    def create_metadata(self, host_patch=None):
        self.metadata = {"info": None, "param_count": None, "params": {},
                         "sample_slots": [], "flat": [], "l33": [], "macros": {}}
        patch = self.host_patch if host_patch is None else host_patch
        self.plugin("create_metadata", [patch, self.meta_builder])
        return self.metadata

    def format_param(self, param_id, value):
        self.uc.mem_write(self.scratch, b"\xEE" * 40)
        n = self.plugin("format_param", [self.host_patch, param_id, self.scratch, 32],
                        floats=[value])
        n = struct.unpack("<i", struct.pack("<I", n))[0]
        raw = bytes(self.uc.mem_read(self.scratch, 40))
        if raw[32:] != b"\xEE" * 8:
            self.violations.append("format_param(%d) wrote past its 32-byte buffer" % param_id)
        if n <= 0:
            return ""
        return raw[:min(n, 31)].split(b"\0")[0].decode("ascii", "replace")

    def create_voice(self, index):
        voice = self.plugin("create_voice", [index])
        if voice == 0:
            raise PluginFault("create_voice(%d) returned NULL" % index)
        self.plugin("voice_set_patch", [voice, self.host_patch])
        return voice

    def destroy_voice(self, voice):
        self.plugin("destroy_voice", [voice])

    def audio(self, name, ints=(), floats=(), stack=()):
        """A call the firmware makes from (or with) the audio interrupt."""
        self.audio_context = True
        self.audio_call = name
        try:
            return self.plugin(name, ints, floats, stack)
        finally:
            self.audio_context = False

    def set_param(self, voices, param_id, value):
        self.patch_values[param_id] = value
        for voice in voices:
            self.audio("voice_on_param_change", [voice, param_id, 1], floats=[value])

    def apply_defaults(self, voices):
        """InstrumentImpl::updateAllPatchParams()."""
        for param_id in sorted(self.metadata["params"]):
            p = self.metadata["params"][param_id]
            if p["default"] is not None:
                self.set_param(voices, param_id, p["default"])

    def midi(self, voice, kind, data1=0, data2=0, pitch_bend=0):
        self.uc.mem_write(self.event, struct.pack(
            "<BBBBhH", kind, 0, data1, data2, pitch_bend, 0))
        self.audio("voice_on_midi_event", [voice, self.ctx, self.event])

    def note_on(self, voice, note, velocity=100):
        self.midi(voice, MIDI_NOTE_ON, note, velocity)

    def note_off(self, voice, note):
        self.midi(voice, MIDI_NOTE_OFF, note, 0)

    def is_active(self, voice):
        return bool(self.audio("voice_is_active", [voice]) & 0xFF)

    def render(self, voice):
        """PsynVoiceWrapper::renderVoiceAudio(): one 128-sample block."""
        self.uc.mem_write(self.out_l, struct.pack("<f", float("nan")) * BLOCK_SIZE)
        self.uc.mem_write(self.out_r, struct.pack("<f", float("nan")) * BLOCK_SIZE)
        self.audio("voice_render_audio",
                   [voice, self.ctx, self.out_l, self.out_r], stack=[0, 0])
        left = struct.unpack("<%df" % BLOCK_SIZE, self.uc.mem_read(self.out_l, 4 * BLOCK_SIZE))
        right = struct.unpack("<%df" % BLOCK_SIZE, self.uc.mem_read(self.out_r, 4 * BLOCK_SIZE))
        return left, right

    def tick_idle(self, voice):
        """PsynVoiceWrapper::tickIdle(): what the firmware calls instead of a
        render for an idle voice when the patch's Voice Sleep is Off."""
        self.audio("voice_tick_idle", [voice, self.ctx])

    def set_tempo(self, bpm, bend_range=2.0):
        self.uc.mem_write(self.ctx, struct.pack("<ff", bpm, bend_range))

    def render_graph(self, voice, count=64):
        buf = self.host_alloc(4 * count)
        self.plugin("voice_render_graph", [voice, buf, count])
        return struct.unpack("<%df" % count, self.uc.mem_read(buf, 4 * count))

    def set_sample(self, pcm, channels=1, rate=44100, base_pitch=60, ready=True,
                   guard="after"):
        """Installs a sample in the read-only pool. `pcm` is bytes of int16.
        guard="after": the data ends at the end of the mapping (an overrun
        faults); guard="before": it starts at the start of the mapping."""
        if self.sample_mapping:
            self.uc.mem_unmap(*self.sample_mapping)
            self.sample_mapping = None
        if self._sample_hook is not None:
            self.uc.hook_del(self._sample_hook)
            self._sample_hook = None
        if pcm is None:
            self.sample = None
            return
        nbytes = len(pcm)
        size = max(PAGE, (nbytes + PAGE - 1) & ~(PAGE - 1))
        if size > SAMPLE_REGION - 2 * PAGE:
            raise PluginFault("sample too large for the emulated pool")
        base = SAMPLE_BASE + PAGE   # leave an unmapped page before
        self.uc.mem_map(base, size, UC_PROT_READ)
        self.sample_mapping = (base, size)
        addr = base + size - nbytes if guard == "after" else base
        addr &= ~1
        # mem_write ignores protections.
        self.uc.mem_write(addr, pcm)
        self.sample = {"addr": addr, "words": nbytes // 2, "channels": channels,
                       "rate": rate, "base_pitch": base_pitch, "ready": ready}
        # Reads inside the mapping but outside the data are out of bounds.
        if guard == "after" and addr > base:
            self._sample_hook = self.uc.hook_add(
                UC_HOOK_MEM_READ, self._on_sample_guard, begin=base, end=addr - 1)
        elif guard != "after" and addr + nbytes < base + size:
            self._sample_hook = self.uc.hook_add(
                UC_HOOK_MEM_READ, self._on_sample_guard,
                begin=addr + nbytes, end=base + size - 1)
        else:
            self._sample_hook = None

    def reset_stack_watermark(self):
        self.uc.mem_write(STACK_BASE, b"\xA5" * STACK_SIZE)

    def stack_high_water(self):
        data = bytes(self.uc.mem_read(STACK_BASE, STACK_SIZE))
        untouched = len(data) - len(data.lstrip(b"\xA5"))
        return STACK_SIZE - untouched


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------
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


def stats(blocks, mono=False):
    peak = 0.0
    energy = 0.0
    n = 0
    finite = True
    for left, right in blocks:
        for v in (left if mono else left + right):
            if not math.isfinite(v):
                finite = False
                continue
            peak = max(peak, abs(v))
            energy += v * v
            n += 1
    return {"peak": peak, "rms": math.sqrt(energy / n) if n else 0.0, "finite": finite}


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


def read_wav_pcm(path):
    with wave.open(path, "rb") as w:
        if w.getsampwidth() != 2:
            raise SystemExit("%s: need 16-bit PCM" % path)
        return w.readframes(w.getnframes()), w.getnchannels(), w.getframerate()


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


# ---- firmware behaviour replayed in Python ---------------------------------
VOICE_SLEEP = {"name": "Voice Sleep", "default": 1.0, "min": 0.0, "max": 1.0,
               "is_enum": True}

# instrumentEditor.h
GRID_TILES = 4 * 4                 # kGridRowsCount * kGridColumnsCount
MAX_SECTION_PARAMS = 30            # kMaxSynthParamStringsCount
MAX_LIST_STRING = 24               # kMaxSynthListStringLen (with the NUL)
MAX_GRID_STRING = 8                # kMaxSynthGridStringLen (with the NUL)
MACRO_TILES = 6                    # DRMS leaves the Velocity tile off the grid


def firmware_params(meta):
    """The parameter list as the firmware holds it: the plugin's own, then
    the Voice Sleep switch PsynLoader::injectVoiceSleepParameter() appends
    when a layout has a section called "Voice"."""
    params = [meta["params"][i] for i in sorted(meta["params"])]
    has_voice = any(sec["name"] == "Voice" or sec["short"] == "Voice" for sec in meta["flat"])
    return params + ([VOICE_SLEEP] if has_voice else [])


def firmware_deserialize(params, stored, same_type):
    """PatchImpl::deserialize() (tracker-ce 24e7d401, PatchImpl.cpp:925-975)
    for the parameter values. `params` is firmware_params(); `stored` is the
    patch file's list of values (None = no value). Returns (accepted,
    values, notes): values[i] is what parameter i ends up with."""
    count = len(params)
    if not same_type and len(stored) != count and len(stored) != count - 1:
        return False, [], ["rejected: other engine type and parameter count"]
    n = min(count, len(stored))
    values = [None] * count
    notes = []
    for i in range(n):                       # first loop: take the file's value
        values[i] = stored[i] if stored[i] is not None else params[i]["default"]
    for i in range(n):                       # second loop: range check
        v = values[i]
        # (value < min || value > max): a NaN passes, as on the device.
        if v is not None and (v < params[i]["min"] or v > params[i]["max"]):
            notes.append("%s: stored %g is outside %g..%g, reset to default %g"
                         % (params[i]["name"], v, params[i]["min"], params[i]["max"],
                            params[i]["default"]))
            values[i] = params[i]["default"]
    for i in range(n, count):                # third loop: not in the file
        values[i] = params[i]["default"]
    return True, values, notes


def tile_labels(sections):
    """cInstrumentEditor's section tiles (SynthPatchEditor.cpp:1424-1548):
    the first matching substring of the section name decides the icon and
    the label; LFO and Envelope tiles are numbered in order of appearance."""
    rules = [("Amp Envelope", "Amp Env", "env", None), ("Amplifier", "Amp", "env", None),
             ("Envelope", "Env", "env", "env"), ("Filter", "Filter", "filter", None),
             ("Voice", "Voice", "gear", None), ("LFO", "LFO", "lfo", "lfo"),
             ("Modulation", "Mod", "mod", None), ("Oscillator", "Osc", "osc", None),
             ("Shaper", "Shp", "shaper", None), ("Kick", "Kick", "kick", None),
             ("Tom", "Tom", "tom", None), ("Snare", "Snare", "snare", None),
             ("Hihat", "Hihat", "hihat", None), ("Cymbal", "Cymbal", "cymbal", None),
             ("Percussion", "Perc", "percussion", None), ("Mixer", "Mixer", "mixer", None),
             ("FX", "FX", "fx", None)]
    counters = {"env": 1, "lfo": 1}
    out = []
    for sec in sections:
        name = sec["name"] or ""
        for needle, label, icon, counter in rules:
            if needle in name:
                if counter:
                    label = "%s %d" % (label, counters[counter])
                    counters[counter] += 1
                break
        else:
            label, icon = (sec["short"] or name), "gear"
        # snprintf / polystrncpy into kMaxSynthGridStringLen bytes. The
        # third element says whether the label survived that.
        out.append((label[:MAX_GRID_STRING - 1], icon, len(label) <= MAX_GRID_STRING - 1))
    return out


def check_metadata(m, report, expect):
    meta = m.metadata
    h = m.header
    params = meta["params"]
    n = len(params)
    report.check(meta["param_count"] == n and sorted(params) == list(range(n)),
                 "metadata: %d parameters with contiguous ids" % n)
    if expect.get("param_count") is not None:
        report.check(n == expect["param_count"],
                     "metadata: parameter count is %d" % expect["param_count"], "got %d" % n)
    bad = []
    for pid, p in sorted(params.items()):
        if not p["name"] or len(p["name"]) > 18:
            bad.append("%d: name %r (1..18 chars)" % (pid, p["name"]))
        if not (math.isfinite(p["min"]) and math.isfinite(p["max"]) and p["min"] < p["max"]):
            bad.append("%d %s: range %r..%r" % (pid, p["name"], p["min"], p["max"]))
        if abs(p["min"]) > 65500 or abs(p["max"]) > 65500:
            bad.append("%d %s: range exceeds half-float storage" % (pid, p["name"]))
        if p["default"] is None or not (p["min"] <= p["default"] <= p["max"]):
            bad.append("%d %s: default %r outside %r..%r"
                       % (pid, p["name"], p["default"], p["min"], p["max"]))
        if p["curve"] in (1, 2) and p["min"] <= 0:
            bad.append("%d %s: exponential curve needs min > 0" % (pid, p["name"]))
        if p["curve"] > 3 or p["macro_op"] > 1:
            bad.append("%d %s: bad curve/macro_op" % (pid, p["name"]))
    report.check(not bad, "metadata: every parameter has a name <= 18 chars, a finite "
                 "range and a default inside it", "; ".join(bad))
    ccs = [p["midi_cc"] for p in params.values() if p["midi_cc"] is not None]
    report.check(len(ccs) == len(set(ccs)) and all(0 <= c < 128 for c in ccs),
                 "metadata: %d MIDI CC assignments, no duplicates" % len(ccs))

    info = meta["info"]
    report.check(info is not None and info["output_channels"] == h.output_channels,
                 "metadata: output channels (%s) match the header (%d)"
                 % (info and info["output_channels"], h.output_channels))

    slots = meta["sample_slots"]
    has_flag = bool(h.flags & FLAG_SAMPLE_SLOTS)
    report.check(bool(slots) == has_flag,
                 "metadata: %d sample slot(s), header HAS_SAMPLE_SLOTS=%d" % (len(slots), has_flag))
    for s in slots:
        report.info("sample slot %r type=%d default_path=%r" % (s["name"], s["type"], s["default_path"]))

    if expect.get("golden"):
        # `golden` is a module with GOLDEN_PARAMS and compare(params).
        golden = expect["golden"]
        problems = golden.compare(params)
        report.check(not problems,
                     "parameter contract: all %d (id, name, min, max, default) rows match the "
                     "golden table in tools/drms_params.py (ids are append-only)"
                     % len(golden.GOLDEN_PARAMS), "; ".join(problems[:6]))

    flat = meta["flat"]
    report.check(1 <= len(flat) <= GRID_TILES - MACRO_TILES,
                 "layout: %d section tiles + %d macro tiles = %d of the %d tiles in the "
                 "Patch Editor grid (no macro tile is pushed out)"
                 % (len(flat), MACRO_TILES, len(flat) + MACRO_TILES, GRID_TILES),
                 "%d sections leave room for only %d macro tiles"
                 % (len(flat), GRID_TILES - len(flat)))
    seen = {}
    slot_seen = set()
    bad = []
    for sec in flat:
        if len(sec["elements"]) > MAX_SECTION_PARAMS:
            bad.append("%s has %d elements" % (sec["name"], len(sec["elements"])))
        for kind, ident in sec["elements"]:
            if kind == 1:
                if ident not in params:
                    bad.append("%s references unknown param %d" % (sec["name"], ident))
                seen[ident] = seen.get(ident, 0) + 1
            elif kind == 2:
                if not (0 <= ident < len(slots)):
                    bad.append("%s references unknown sample slot %d" % (sec["name"], ident))
                slot_seen.add(ident)
            elif kind != 0:
                bad.append("%s has element type %d" % (sec["name"], kind))
    missing = [params[p]["name"] for p in params if p not in seen]
    dup = [params[p]["name"] for p, c in seen.items() if c > 1]
    report.check(not bad and not missing and not dup and len(slot_seen) == len(slots),
                 "layout: every parameter and sample slot appears exactly once on the Tracker pages",
                 "; ".join(bad + ["missing: %s" % missing if missing else "",
                                  "duplicated: %s" % dup if dup else ""]))
    for sec in flat:
        names = []
        for kind, ident in sec["elements"]:
            names.append("[%s]" % slots[ident]["name"] if kind == 2 else params[ident]["name"])
        report.info("page %-18s (%s): %s" % (sec["name"], sec["short"], ", ".join(names)))
    has_voice = any(sec["name"] == "Voice" or sec["short"] == "Voice" for sec in flat)
    if h.flags & FLAG_IDLE_SLEEP:
        report.check(has_voice, "layout: a 'Voice' page exists, so the firmware can add "
                     "its Voice Sleep switch")
    # Lists and labels the Patch Editor builds, with its buffer sizes.
    bad = []
    for sec in flat:
        shown = len(sec["elements"]) + (1 if sec["name"] == "Voice" else 0)
        if shown > MAX_SECTION_PARAMS:
            bad.append("%s lists %d entries (the editor shows %d)"
                       % (sec["name"], shown, MAX_SECTION_PARAMS))
        if len(sec["name"]) > MAX_LIST_STRING - 1:
            bad.append("section name %r is cut at %d characters" % (sec["name"], MAX_LIST_STRING - 1))
    for pid, p in sorted(params.items()):
        if len(p["name"]) > MAX_LIST_STRING - 1:
            bad.append("parameter name %r is cut" % p["name"])
    labels = tile_labels(flat)
    for sec, (label, _icon, fits) in zip(flat, labels):
        if not fits:
            bad.append("tile label of %r is cut to %r" % (sec["name"], label))
    report.check(not bad, "layout: every section list, section name, parameter name and tile "
                 "label fits the Patch Editor's buffers", "; ".join(bad))
    if expect.get("tiles"):
        got = []
        for sec, (label, icon, _fits) in zip(flat, labels):
            names = ["[%s]" % slots[ident]["name"] if kind == 2 else params[ident]["name"]
                     for kind, ident in sec["elements"]]
            got.append((sec["name"], label, icon, names))
        want = [tuple(t) for t in expect["tiles"]]
        diffs = ["tile %d is %r, expected %r" % (i + 1, g, w)
                 for i, (g, w) in enumerate(zip(got, want)) if tuple(g) != tuple(w)]
        if len(got) != len(want):
            diffs.append("%d tiles, expected %d" % (len(got), len(want)))
        report.check(not diffs, "layout: the %d section tiles, as SynthPatchEditor.cpp labels "
                     "them, are: %s" % (len(got), ", ".join(
                         "%s (%s)" % (label, icon) for _n, label, icon, _e in got)),
                     "; ".join(diffs[:3]))

    bad = []
    for sec in meta["l33"]:
        for group in [sec] + sec["subsections"]:
            if len(group["elements"]) > 9:
                bad.append("%s: %d elements in a 3x3 page" % (group["name"], len(group["elements"])))
            for kind, ident in group["elements"]:
                if kind == 1 and ident not in params:
                    bad.append("unknown param %d" % ident)
    report.check(not bad, "layout: 3x3 layout (Polyend Synth) is consistent", "; ".join(bad))

    bad = []
    for index, macro in sorted(meta["macros"].items()):
        if not (0 <= index < 8):
            bad.append("macro index %d" % index)
        if macro["name"] is None or len(macro["name"]) > 20:
            bad.append("macro %d name %r" % (index, macro["name"]))
        if len(macro["modifiers"]) > 6:
            bad.append("macro %d has %d modifiers (patch files hold 6)"
                       % (index, len(macro["modifiers"])))
        for pid, amount in macro["modifiers"]:
            if pid not in params or not (-2.0 <= amount <= 2.0):
                bad.append("macro %d modifier (%d, %g)" % (index, pid, amount))
    report.check(not bad, "macros: %d default macros reference valid parameters"
                 % len(meta["macros"]), "; ".join(bad))


def flatten(blocks):
    return [v for left, right in blocks for v in left + right]


def relative_difference(a, b):
    energy = sum(v * v for v in a) or 1.0
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)) / energy)


def estimate_frequency(samples, lo_hz, hi_hz):
    """Fundamental by autocorrelation peak, like host/test_util.h."""
    best, best_lag = -1.0, 1
    n = len(samples)
    for lag in range(int(SAMPLE_RATE / hi_hz), int(SAMPLE_RATE / lo_hz) + 1):
        acc = sum(samples[i] * samples[i + lag] for i in range(n - lag)) / (n - lag)
        if acc > best:
            best, best_lag = acc, lag
    return SAMPLE_RATE / best_lag


def run_self_test(path, report):
    """The checks above are only worth something if they can fail."""
    print("\n[self-test] deliberately broken inputs must be caught")
    blob = bytearray(open(path, "rb").read())
    tmp = path + ".selftest"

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
    try:
        os.remove(tmp)
    except OSError:
        pass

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


def check_owners(m, voice, report):
    """Compare attacks with identical mixer history and different lane history."""
    def attack(sound, action, prime):
        m.audio("voice_reset", [voice])
        m.apply_defaults([voice])
        for pid, value in ((0,sound), (3,-1), (5,1), (6,0), (16,0), (19,1), (26,0)):
            m.set_param([voice], pid, value)
        if prime:
            m.note_on(voice, 60, 127)
        # Keep the mixer awake even in the unprimed control.
        m.note_on(voice, 64, 127)
        for _ in range(18):
            m.render(voice)
        if action == "reset":
            m.audio("voice_reset", [voice])
        else:
            m.note_on(voice, 62, 127)
        for _ in range(22):
            m.render(voice)
        for pid, value in ((3,1), (5,.5), (6,1)):
            m.set_param([voice], pid, value)
        m.note_on(voice, 60, 127)
        return flatten([m.render(voice) for _ in range(24)])

    for sound in (9,10,90,93):
        for action in ("reset","choke"):
            clean = attack(sound, action, False)
            report.check(any(clean) and clean == attack(sound, action, True),
                         f"recipe {sound}: independent of pre-{action} owner")


def run_drms(path, report, json_out=None):
    """Loads DRMS.psyn, checks its header and metadata, and plays one voice."""
    print("\n[1] DRMS: header, metadata and audio")
    h = Header(open(path, "rb").read())
    report.check(h.code_name == "DRMS" and h.type_id_wave == 701 and h.type_id_play_tracker == 701,
                 "header: code name %r, type ids %d/%d (expected DRMS, 701/701)"
                 % (h.code_name, h.type_id_wave, h.type_id_play_tracker))
    report.check(h.default_voices == 1 and h.max_voices == 1 and h.output_channels == 2,
                 "header: default voices %d, max voices %d, %d output channels (expected 1, 1, 2)"
                 % (h.default_voices, h.max_voices, h.output_channels))
    want_flags = FLAG_IDLE_SLEEP | FLAG_RANDOMIZE
    report.check(h.flags == want_flags,
                 "header: flags 0x%x (idle sleep and randomizer)"
                 % h.flags, "expected 0x%x" % want_flags)

    m = Machine(path)
    m.create_metadata()
    import drms_params
    check_metadata(m, report, {"param_count": 112, "golden": drms_params,
        "tiles": [(name, label, icon, [r[1] for r in drms_params.GOLDEN_PARAMS[i*10:(i+1)*10 if i<9 else 112]])
                  for i,(name,label,icon) in enumerate([
                      ("1 Kick", "Kick", "kick"), ("2 Snare", "Snare", "snare"),
                      ("3 Closed Hihat", "Hihat", "hihat"), ("4 Open Hihat", "Hihat", "hihat"),
                      ("5 Percussion Clap", "Perc", "percussion"),
                      ("6 Percussion Bell", "Perc", "percussion"),
                      ("7 Cymbal", "Cymbal", "cymbal"),
                      ("8 Percussion Rim", "Perc", "percussion"),
                      ("9 Tom", "Tom", "tom"), ("Voice", "Voice", "gear")])]})
    macros = m.metadata["macros"]
    report.check(set(macros) == set(range(6)) and all(
        macros[i]["modifiers"] == [(pid, 1.)]
        for i, pid in enumerate((90, 91, 92, 1, 11, 28))), "M1-M6 only, no Velocity target")
    params = firmware_params(m.metadata)
    stored = [p["default"] for p in params[:-2]]
    accepted, values, _ = firmware_deserialize(params, stored, True)
    report.check(accepted and values[-2] == params[-2]["default"], "short patch inherits missing default")
    voice = m.create_voice(0)
    m.apply_defaults([voice])
    report.check(not m.is_active(voice), "starts idle")
    m.note_on(voice, 60, 127)
    m.note_on(voice, 64, 52)
    blocks = [m.render(voice) for _ in range(6)]
    flat = [v for left, right in blocks for v in left + right]
    report.check(all(math.isfinite(x) and abs(x)<1 for x in flat) and max(map(abs, flat))>.001,
                 "kick and hat produce finite audible output")
    report.check(m.is_active(voice), "kit is awake")

    def hit(notes, release=False):
        m.audio("voice_reset", [voice])
        for note, velocity in notes:
            m.note_on(voice, note, velocity)
        a = m.render(voice)[0]
        if release:
            m.note_off(voice, 64)
        return list(a) + list(m.render(voice)[0])

    kick = hit([(60, 127)])
    hat = hit([(64, 127)])
    both = hit([(60, 127), (64, 127)])
    report.check(any(kick) and any(hat) and
                 max(abs(x+y-z) for x,y,z in zip(kick,hat,both)) < .00001,
                 "simultaneous kick and hat sum correctly")
    report.check(both == hit([(60, 127), (64, 127)], True), "note-off cannot retrigger")
    quiet = hit([(60, 40)])
    report.check(abs(max(map(abs,quiet))/max(map(abs,kick)) - (40/127)**2) < .001,
                 "velocity applied exactly once")
    labels = []
    for i,p in m.metadata["params"].items():
        labels.extend(m.format_param(i, p[key]) for key in ("min","default","max"))
    axes = []
    for sound in range(int(m.metadata["params"][0]["max"])+1):
        m.set_param([voice], 0, sound)
        axes.append(m.format_param(1, .5))
        labels.extend([m.format_param(0, sound), axes[-1], m.format_param(2, 1),
                       m.format_param(3, -1), m.format_param(4, 1)])
    report.check(axes[0].startswith("Punch") and axes[0]!=axes[1] and
                 m.format_param(3, .5).endswith("st"), "formatters follow Sound")
    bad = [s for s in labels if not s or len(s)>23 or "plaits" in s.lower() or "mutable" in s.lower()]
    report.check(not bad, "formatted values fit the display", str(bad[:3]))
    m.patch_sets.clear()
    m.plugin("randomize_patch", [m.host_patch, 1234])
    report.check({p for p,_,_,_ in m.patch_sets} == {10*i+j for i in range(9) for j in (1,2)}
                 and all(has and 0<=x<=1 for _,has,x,_ in m.patch_sets), "randomizer only changes axes")
    m.audio("voice_reset", [voice])
    for pid,spec in m.metadata["params"].items():
        m.set_param([voice], pid, spec["max"])
    m.note_on(voice, 72, 127)
    left, right = m.render(voice)
    report.check(all(math.isfinite(x) for x in left+right) and any(right),
                 "all 112 controls changed before one render")
    check_owners(m, voice, report)
    from drms_gate import measure, LIMIT, TARGET
    results, stack = measure(m, voice, drms_params.MODELS)
    peak = max(row[2] for row in results)
    limit = min(LIMIT, float(os.environ.get("DRMS_TEST_LIMIT", LIMIT)))
    report.check(0 < peak < limit, f"CPU peak {peak} instructions below {limit:.1f}")
    report.check(peak < TARGET, f"CPU headroom: peak below 50% ({TARGET:.1f} instructions)")
    report.check(0 < stack < 8192, f"stack high-water {stack} bytes")
    report.check(m.arena.peak < ARENA_SIZE//4, f"arena peak {m.arena.peak} bytes below 25%")
    live_bytes = m.arena.used()
    m.destroy_voice(voice)
    report.check(not m.violations, "no host-callback or memory violations", "; ".join(m.violations[:3]))
    report.info("image %d bytes (code %d, rodata %d, data %d, bss %d); arena in use after metadata and one voice: %d (peak %d)"
                % (h.loaded_size, h.code_size, h.rodata_size, h.data_size, h.bss_size,
                   live_bytes, m.arena.peak))
    if json_out:
        with open(json_out, "w") as f:
            json.dump({"header": {"code_name": h.code_name, "type_id": h.type_id_wave,
                                  "voices": h.max_voices}, "cpu": results, "stack": stack,
                       "arena_peak": m.arena.peak}, f, indent=1)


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
