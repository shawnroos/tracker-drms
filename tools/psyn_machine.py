"""Cortex-M7 execution, host trampolines and memory guards.
Copyright (c) 2026 DRMS contributors. MIT License (see LICENSE).
"""
import struct
from unicorn import arm_const as A
from unicorn import (
    Uc, UcError, UC_ARCH_ARM, UC_MODE_THUMB,
    UC_MODE_MCLASS, UC_HOOK_CODE, UC_HOOK_MEM_WRITE, UC_HOOK_MEM_UNMAPPED,
    UC_PROT_READ, UC_PROT_WRITE, UC_PROT_EXEC, UC_PROT_ALL
)
from psyn_abi import (
    PSYN_API_VERSION, HOST_API_FUNCTIONS, ARENA_SIZE, SAMPLE_RATE,
    BLOCK_SIZE, ARENA_BASE, HOST_BASE, HOST_SIZE,
    STACK_BASE, STACK_SIZE, TRAMP_BASE, TRAMP_SIZE,
    RETURN_ADDRESS, PAGE, PluginFault, f2u
)
from psyn_loader import Header, Arena, Loader
from psyn_patch import PatchApi
from psyn_metadata import MetadataApi
from psyn_audio import AudioApi


class Machine(Loader, PatchApi, MetadataApi, AudioApi):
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

    def reset_stack_watermark(self):
        self.uc.mem_write(STACK_BASE, b"\xA5" * STACK_SIZE)

    def stack_high_water(self):
        data = bytes(self.uc.mem_read(STACK_BASE, STACK_SIZE))
        untouched = len(data) - len(data.lstrip(b"\xA5"))
        return STACK_SIZE - untouched
