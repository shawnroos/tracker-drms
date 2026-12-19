"""Metadata callbacks and firmware editor layout checks.
Copyright (c) 2026 DRMS contributors. MIT License (see LICENSE).
"""
import math
import struct
from psyn_abi import FLAG_SAMPLE_SLOTS, FLAG_IDLE_SLEEP


class MetadataApi:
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


# instrumentEditor.h
GRID_TILES = 4 * 4                 # kGridRowsCount * kGridColumnsCount
MAX_SECTION_PARAMS = 30            # kMaxSynthParamStringsCount
MAX_LIST_STRING = 24               # kMaxSynthListStringLen (with the NUL)
MAX_GRID_STRING = 8                # kMaxSynthGridStringLen (with the NUL)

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
                     "independent golden table (ids are append-only)"
                     % len(golden.GOLDEN_PARAMS), "; ".join(problems[:6]))

    macro_tiles = len(meta["macros"])
    flat = meta["flat"]
    report.check(1 <= len(flat) <= GRID_TILES - macro_tiles,
                 "layout: %d section tiles + %d macro tiles = %d of the %d tiles in the "
                 "Patch Editor grid (no macro tile is pushed out)"
                 % (len(flat), macro_tiles, len(flat) + macro_tiles, GRID_TILES),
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
        shown = len(sec["elements"]) + (1 if "Voice" in (sec["name"], sec["short"]) else 0)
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
