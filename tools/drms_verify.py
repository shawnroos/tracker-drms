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


def check_expression(m, voice, report):
    if len(m.metadata['params']) < 136:
        report.check(False, "missing expression controls")
        return
    def hit(note, velocity=114, *, strokes=1, touch=0, grip=0, preview=1, morph=0, spread=.5, saturate=0):
        m.audio("voice_reset", [voice])
        m.apply_defaults([voice])
        for pid, value in enumerate((preview, strokes, touch, grip, morph, saturate), 130):
            m.set_param([voice], pid, value)
        m.set_param([voice],41,spread)
        m.note_on(voice, note, velocity)
        return flatten([m.render(voice) for _ in range(48)])

    report.check([m.format_param(pid,x) for pid,x in
                  [(131,1),(131,2),(132,0),(132,.5),(133,-1),(133,0),(133,1)]] ==
                 ['Off','On','Off','50 %','Tight 100 %','Neutral','Loose 100 %'],
                 "expression labels")
    report.check(m.format_param(134,0)=='Classic' and m.format_param(134,1)=='Morph' and
                 hit(67)==hit(67,morph=1) and hit(67,spread=1)!=hit(67,morph=1,spread=1),
                 "Morph mode: neutral centre and new clap path")
    report.check(m.format_param(135,0)=='Off' and
                 len({tuple(hit(60,saturate=x)) for x in (0,.5,1)})==3,
                 "master saturation sweep")
    for key in (61,63,66,68,70):
        normal = hit(key-1)
        alternate = hit(key,strokes=2)
        report.check(normal == hit(key) == hit(key-1,strokes=2) and
                     alternate != normal and any(alternate), f"alternate stroke {key}")
    report.check(hit(61,strokes=2,preview=2)==hit(60), "preview reserves normal kick")
    report.check(hit(62,90,touch=1)==hit(62,90) and
                 len({tuple(hit(62,66,touch=x)) for x in (0,.5,1)})==3 and
                 hit(62,120,touch=1)!=hit(62,120), "Touch depth and neutral velocity")
    for note in (60,62,64,65,67,71,54):
        distinct = len({tuple(hit(note,grip=x)) for x in (-1,0,1)})
        report.check(distinct==(1 if note in (60,54) else 3), f"Grip selectivity {note}")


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

    for sound in (9,10,90,93,103,110,118,131,134,141):
        clean = stolen(sound, False)
        report.check(any(clean) and clean == stolen(sound, True),
                     f"recipe {sound}: independent of stolen owner")
        for action in ("reset","choke"):
            clean = attack(sound, action, False)
            report.check(any(clean) and clean == attack(sound, action, True),
                         f"recipe {sound}: independent of pre-{action} owner")


def check_kit_macros(m, voice, report):
    # Replay PatchImpl's additive bipolar calculation: range * amount * M / 200.
    # Compare the resulting audio to independent direct edits of each knob.
    for axis, name in enumerate("ABC"):
        macro=m.metadata['macros'][3+axis]
        [(target,amount)]=macro['modifiers']
        spec=m.metadata['params'][target]
        report.check([m.format_param(target,x) for x in (.5,1,1.5)]==
                     ['-100 %','Neutral','+100 %'], f'Kit {name} display')
        for slot,note in enumerate((60,62,64,65,67,69,71,72,55)):
            local=(slot*10+1,slot*10+2,136+slot)[axis]
            bias=.5 if axis==2 else 0
            base=.25 if slot%2 else .75
            def record():
                m.audio('voice_reset',[voice])
                m.note_on(voice,note,100)
                return flatten([m.render(voice) for _ in range(18)])
            def turn(position):
                m.set_param([voice],target,spec['default']+
                            position*amount*(spec['max']-spec['min'])/200)
            m.apply_defaults([voice])
            m.set_param([voice],134,slot%2)
            m.set_param([voice],local,base+bias)
            centre=record()
            turn(-50)
            low=record()
            turn(50)
            high=record()
            turn(0)
            restored=record()
            m.set_param([voice],local,base/2+bias)
            manual_low=record()
            m.set_param([voice],local,(1+base)/2+bias)
            manual_high=record()
            report.check(low==manual_low and high==manual_high and centre==restored
                         and low!=high, f'Kit {name} slot {slot+1}: relative sweep and exact return')
    # Match a live move (including a local edit under modulation) to the
    # same direct edits. Each block is compared, including the return trip.
    def live(use_macros, mode, move=True):
        m.audio('voice_reset',[voice])
        m.apply_defaults([voice])
        m.set_param([voice],134,mode)
        m.set_param([voice],132,.5)
        for note in (60,62,65,55):
            m.note_on(voice,note,110)
        blocks=[]
        for block in range(24):
            if block==2 and move:
                if use_macros:
                    for pid,x in enumerate((1.25,.75,1.25),145):
                        m.set_param([voice],pid,x)
                else:
                    for s in (0,1,3,8):
                        for pid,x in ((10*s+1,.75),(10*s+2,.25),(136+s,1.25)):
                            m.set_param([voice],pid,x)
            if block==6:
                m.set_param([voice],1,.25 if use_macros or not move else .625)
            if block==10 and move:
                if use_macros:
                    for pid in (145,146,147):
                        m.set_param([voice],pid,1)
                else:
                    for s in (0,1,3,8):
                        for pid,x in ((10*s+1,.5 if s else .25),(10*s+2,.5),(136+s,1)):
                            m.set_param([voice],pid,x)
            if block==16:
                m.note_on(voice,60,110)
            blocks.append(m.render(voice))
        return blocks
    for mode in (0,1):
        sweep=live(True,mode)
        report.check(sweep==live(False,mode) and sweep[3:6]!=live(False,mode,False)[3:6],
                     f'Live Kit A/B/C with Touch, local edit and return in mode {mode}')
    m.apply_defaults([voice])


def check_third(m, voice, report):
    for slot, note in enumerate((60,62,64,65,67,69,71,72,55)):
        def hit(pid, value):
            m.audio("voice_reset", [voice])
            m.apply_defaults([voice])
            m.set_param([voice], pid, value)
            m.note_on(voice, note, 100)
            return flatten([m.render(voice) for _ in range(22)])
        pid = 136+slot
        lo, mid, hi = (hit(pid, x) for x in (.5,1,1.5))
        report.check(lo != mid and mid != hi and lo != hi and
                     hit(136+(slot+1)%9, 1.5) == mid and
                     all(math.isfinite(x) and abs(x)<1 for x in lo+mid+hi),
                     f"slot {slot+1}: independent third knob and no leakage")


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


def check_preview(m, voice, report):
    # The host forwards key-up only if the plugin claims the note.
    def claimed():
        return bool(m.audio('voice_handles_note', [voice, 60]) & 255)

    def start(setting):
        m.audio('voice_reset', [voice])
        m.apply_defaults([voice])
        m.set_param([voice], 130, setting)
        m.note_on(voice, 60, 100)

    start(1)
    report.check(not claimed(), 'normal patch: browser C is just a kick')
    kick = [m.render(voice) for _ in range(90)]
    start(1)
    m.note_off(voice, 60)
    report.check(kick == [m.render(voice) for _ in range(90)], 'ordinary kick ignores release')
    # Match the gallery's first step at the actual kit velocity.
    m.audio('voice_reset', [voice])
    m.note_on(voice, 60, 114)
    m.note_on(voice, 64, 90)
    reference = [m.render(voice) for _ in range(90)]
    start(2)
    report.check(claimed() and m.audio('voice_handles_any_note', [voice]) & 255
                 and m.audio('voice_get_last_note', [voice]) == 60
                 and m.is_active(voice), 'preview routes release and All Notes Off')
    m.note_off(voice, 36)
    playing = [m.render(voice) for _ in range(90)]
    report.check(claimed() and playing[:43] == reference[:43] and playing[43:] != reference[43:],
                 'unrelated release cannot cancel the groove')
    m.note_on(voice, 60, 100)
    for _ in range(605):
        m.render(voice)
    report.check(claimed(), 'preview retrigger restarts from step one')
    for _ in range(90):
        m.render(voice)
    report.check(not claimed(), 'one pass even without key-up')
    for action in ('release', 'zero', 'disable', 'change', 'reset'):
        start(2)
        audio = [m.render(voice)]
        if action == 'release':
            m.note_off(voice, 60)
        elif action == 'zero':
            m.note_on(voice, 60, 0)
        elif action == 'reset':
            m.audio('voice_reset', [voice])
        else:
            m.set_param([voice], 130, 1 if action == 'disable' else 3)
        audio.extend(m.render(voice) for _ in range(89))
        expected = not any(flatten(audio[1:])) if action == 'reset' else audio == reference
        report.check(not claimed() and expected, f'preview {action}: no later steps')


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
    check_metadata(m, report, {"param_count": 148, "golden": drms_params,
        "tiles": [(name, label, icon, drms_params.page(i))
                  for i,(name,label,icon) in enumerate([
                      ("1 Kick", "Kick", "kick"), ("2 Snare", "Snare", "snare"),
                      ("3 Closed Hihat", "Hihat", "hihat"), ("4 Open Hihat", "Hihat", "hihat"),
                      ("5 Percussion Clap", "Perc", "percussion"),
                      ("6 Percussion Bell", "Perc", "percussion"),
                      ("7 Cymbal", "Cymbal", "cymbal"),
                      ("8 Percussion Rim", "Perc", "percussion"),
                      ("9 Tom", "Tom", "tom"), ("Kit", "Voice", "gear")])]})
    report.check(all(sec['elements']==[(1,p) for p in drms_params.page_ids(i)]
                     for i,sec in enumerate(m.metadata['flat'])),
                 "Kit selectors and drum sends use the original slot IDs")
    macros = m.metadata["macros"]
    report.check(set(macros) == set(range(6)) and all(
        macros[i]["modifiers"] == [(pid, 1.)]
        for i, pid in enumerate((90, 91, 92, 145, 146, 147))), "M1-M6 only, no Velocity target")
    report.check(all(macros[3+i]['name']=='Kit '+axis and macros[3+i]['bipolar']
                     and m.metadata['params'][145+i]['macro_op']==0
                     for i,axis in enumerate('ABC')), "M4–M6 are bipolar additive Kit A/B/C")
    params = firmware_params(m.metadata)
    for version, count in (('0.1',112), ('0.2',130), ('0.3',131), ('0.4–0.7',136), ('0.8–0.9',145)):
        for sleep in (0,1):
            old = [p["max"] for p in params[:count]] + [sleep]
            accepted, migrated, _ = firmware_deserialize(params, old, True)
            expected = old[:-1] + [p['default'] for p in params[count:]]
            report.check(accepted and len(migrated)==149 and migrated==expected,
                         f"{version} patch, Voice Sleep {sleep}: old settings retained, missing controls neutral")
    for sleep in (0,1):
        patch = [p['default'] for p in params]
        patch[0],patch[130],patch[135],patch[136],patch[144] = 141,39,.75,.5,1.5
        patch[145:] = [.75,1.5,.5,sleep]
        accepted,values,notes = firmware_deserialize(params,patch,True)
        report.check(accepted and not notes and values==patch, f'0.10 retains Voice Sleep {sleep} and new IDs')
    report.check([m.format_param(136,x) for x in (.5,1,1.5)]==['0 %','50 %','100 %'],
                 'third knob displays 0–100% with neutral centre')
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
    report.check(m.format_param(0,100)=='Felt Kick' and
                 m.format_param(0,128)=='Stick Tip' and
                 m.format_param(0,141)=='Cold Steps' and axes[-1]=='50 %' and
                 m.format_param(130,39)=='Tin Spring' and
                 m.format_param(130,40)=='Hand to Hand' and
                 m.format_param(130,47)=='Brake Dust', 'expanded sound and preview IDs')
    report.check(set(axes)=={'50 %'} and m.format_param(2,1)=='100 %' and
                 m.format_param(3, .5).endswith("st"), "named controls show the percentage only")
    bad = [s for s in labels if not s or len(s)>23 or "plaits" in s.lower() or "mutable" in s.lower()]
    report.check(not bad, "formatted values fit the display", str(bad[:3]))
    m.patch_sets.clear()
    m.audio("randomize_patch", [m.host_patch, 1234])
    fields = set(range(90)) | set(range(112,131)) | set(range(136,145))
    report.check(len(m.patch_sets)==len(fields) and {p for p,_,_,_ in m.patch_sets}==fields and
                 all(has and source==2 and params[p]['min']<=x<=params[p]['max']
                     for p,has,x,source in m.patch_sets),
                 "Randomize Patch writes nine complete slots and Preview only")
    m.audio("voice_reset", [voice])
    for pid,spec in m.metadata["params"].items():
        m.set_param([voice], pid, spec["max"])
    m.note_on(voice, 72, 127)
    left, right = m.render(voice)
    report.check(all(math.isfinite(x) for x in left+right) and any(right),
                 "all 148 controls changed before one render")
    check_expression(m, voice, report)
    check_preview(m, voice, report)
    check_pitch(m, voice, report)
    check_third(m, voice, report)
    check_kit_macros(m, voice, report)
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
