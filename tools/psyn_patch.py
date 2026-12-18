"""Patch callbacks, samples and Tracker stored-value compatibility.
Copyright (c) 2026 DRMS contributors. MIT License (see LICENSE).
"""
import struct
from unicorn import arm_const as A
from unicorn import UC_HOOK_MEM_READ, UC_PROT_READ
from psyn_abi import SAMPLE_BASE, SAMPLE_REGION, PAGE, PluginFault, u2f


class PatchApi:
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


# ---- firmware behaviour replayed in Python ---------------------------------
VOICE_SLEEP = {"name": "Voice Sleep", "default": 1.0, "min": 0.0, "max": 1.0,
               "is_enum": True}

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
