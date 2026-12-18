"""DRMS-specific editor, voice and resource contracts.
Copyright (c) 2026 DRMS contributors. MIT License (see LICENSE).
"""
import json
import math
import os
from psyn_abi import FLAG_IDLE_SLEEP, FLAG_RANDOMIZE, ARENA_SIZE
from psyn_loader import Header
from psyn_patch import firmware_params, firmware_deserialize
from psyn_metadata import check_metadata
from psyn_audio import flatten
from psyn_machine import Machine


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

    def stolen(sound, prime):
        m.audio("voice_reset", [voice])
        m.apply_defaults([voice])
        m.set_param([voice], 40, sound)
        if prime:
            # Muted, equally old owners tie: slot 1 is stolen first.
            for slot, note in enumerate((60,62,64,65)):
                for field, value in ((0,sound),(3,-1),(6,0),(9,0)):
                    m.set_param([voice], 10*slot+field, value)
                m.note_on(voice, note, 127)
            for _ in range(18):
                m.render(voice)
        m.note_on(voice, 67, 127)
        left = [x for _ in range(13) for x in m.render(voice)[0]]
        start = 96 if prime else 0  # eight 12-sample fade blocks
        return left[start:start+12*128]

    for sound in (9,10,90,93):
        clean = stolen(sound, False)
        report.check(any(clean) and clean == stolen(sound, True),
                     f"recipe {sound}: independent of stolen owner")
        for action in ("reset","choke"):
            clean = attack(sound, action, False)
            report.check(any(clean) and clean == attack(sound, action, True),
                         f"recipe {sound}: independent of pre-{action} owner")


def check_pitch(m, voice, report):
    for slot, note in enumerate((60,62,64,65,67,69,71,72,55)):
        env = 112 + slot*2
        def hit(depth, ms):
            m.audio("voice_reset", [voice])
            m.apply_defaults([voice])
            m.set_param([voice], env, depth)
            m.set_param([voice], env+1, ms)
            m.note_on(voice, note, 127)
            return flatten([m.render(voice) for _ in range(14)])
        dry = hit(1, 1)
        fast = hit(3, 3)
        slow = hit(3, 60)
        report.check(dry == hit(1, 100) and dry != fast and fast != slow and
                     all(math.isfinite(v) for v in fast+slow) and
                     m.format_param(env, 1) == "Off" and
                     m.format_param(env, 3) == "+24.0 st" and
                     m.format_param(env+1, 12) == "12.0 ms",
                     f"slot {slot+1}: pitch amount, time, bypass and units")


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
    check_metadata(m, report, {"param_count": 130, "golden": drms_params,
        "tiles": [(name, label, icon, drms_params.page(i))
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
    for sleep in (0,1):
        old = [p["default"] for p in params[:112]] + [sleep]
        accepted, migrated, _ = firmware_deserialize(params, old, True)
        report.check(accepted and len(migrated)==131 and migrated == [p["default"] for p in params],
                     f"0.1 patch, Voice Sleep {sleep}: new pitch controls start neutral")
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
                 "all 130 controls changed before one render")
    check_pitch(m, voice, report)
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
    failures = m.violations + m.forbidden_calls
    report.check(not failures, "no host-callback or memory violations", "; ".join(failures[:3]))
    report.info("image %d bytes (code %d, rodata %d, data %d, bss %d); arena in use after metadata and one voice: %d (peak %d)"
                % (h.loaded_size, h.code_size, h.rodata_size, h.data_size, h.bss_size,
                   live_bytes, m.arena.peak))
    if json_out:
        with open(json_out, "w") as f:
            json.dump({"header": {"code_name": h.code_name, "type_id": h.type_id_wave,
                                  "voices": h.max_voices}, "cpu": results, "stack": stack,
                       "arena_peak": m.arena.peak}, f, indent=1)
