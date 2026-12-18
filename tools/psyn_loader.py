"""Image validation, arena allocation and Thumb relocations.
Copyright (c) 2026 DRMS contributors. MIT License (see LICENSE).
"""
import struct
from unicorn import UC_HOOK_MEM_WRITE
from psyn_abi import (
    PSYN_MAGIC, PSYN_API_VERSION, FLAG_TICK_IDLE, FLAG_RANDOMIZE,
    HEADER_FORMAT, HEADER_SIZE, PLUGIN_API_FUNCTIONS, ARENA_SIZE,
    PluginFault
)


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

class Loader:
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
