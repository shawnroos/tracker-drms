"""Measure complete audio blocks, including MIDI and parameter callbacks."""
from unicorn import UC_HOOK_BLOCK
from psyn_abi import ARENA_SIZE

CYCLES = 1741497
LIMIT = CYCLES * .60 / 2
TARGET = CYCLES * .50 / 2
BURSTS = {0: (45,), 2: (60,62,64,65), 4: (67,69,71,72)}


def measure(m, voice, models, recipes=None):
    results = []
    m.apply_defaults([voice])
    for slot in range(9):
        m.set_param([voice], slot*10+9, 0)
    hook = m.uc.hook_add(UC_HOOK_BLOCK, m._on_block, begin=m.arena_base,
                         end=m.arena_base + ARENA_SIZE)
    m.uc.ctl_flush_tb()
    m.reset_stack_watermark()

    def scene(sound, count, automate=False, send=1, restrike=False, bend=False, expressive=False, macros=False):
        m.audio("voice_reset", [voice])
        for pid,value in enumerate((2,1,1,1,1) if expressive else (1,0,0,0,0),131):
            m.set_param([voice],pid,value)
        for pid in (145,146,147):
            m.set_param([voice],pid,1)
        for i in range(9):
            m.set_param([voice],94+i,send)
            m.set_param([voice],136+i,.72 if automate else 1)
            m.set_param([voice],112+2*i,5 if bend else 1)
            m.set_param([voice],113+2*i,100 if bend else 12)
            for field,x in ((0,sound),(1,.5),(2,.5),(7,0),(8,.55 if automate else .85)):
                m.set_param([voice], 10*i+field, x)
        for pid in (91,92):
            m.set_param([voice], pid, 1)
        counts = []
        m.count_instructions = True
        for block in range(8):
            m.instructions = 0
            if automate:
                # Occupy all nine filter histories, then move all three nonlinear
                # axes, pan, filter and compressor together on a busy block.
                notes = BURSTS.get(block, ())
                if block == 6:
                    if restrike:
                        notes = (61,63,64,66) if expressive else BURSTS[2]
                    if expressive:
                        m.set_param([voice],133,-1)
                        m.set_param([voice],135,.6)
                    if macros:
                        for pid,x in enumerate((1.125,.875,1.25),145):
                            m.set_param([voice],pid,x)
                    for i in range(9):
                        m.set_param([voice],136+i,1.37)
                        for field,x in ((1,.72),(2,.36),(7,.65),(8,.98)):
                            m.set_param([voice], 10*i+field, x)
                    m.set_param([voice],91,.7)
            else:
                notes = (60,62,64,65)[:count] if block in (0,4) else ()
                if block == 2 and count == 4:
                    for i in range(9):
                        m.set_param([voice], 10*i+8, .84 if i%2 else .14)
                        m.set_param([voice], 10*i+1, .73)
            for note in notes:
                m.note_on(voice, note, 127)
            m.render(voice)
            counts.append(m.instructions)
        m.count_instructions = False
        label = f'auto {sound} send={send}' if automate else str([sound]*count)
        if restrike:
            label += ' + MIDI'
        if bend:
            label += ' + pitch'
        if expressive:
            label += ' + expression'
        if macros:
            label += ' + kit macros'
        row = (label, sum(counts)//len(counts), max(counts))
        results.append(row)
        if not automate:
            print("  CPU %-21s mean %d max %d" % row)

    try:
        for i in models:
            scene(i,1)
        if models:
            # Put the most expensive source last, after four different owners.
            worst = max(zip(models, results), key=lambda item: item[1][2])[0]
            for i in models:
                if i != worst:
                    scene(i,4)
            scene(worst,4)
        recipes = range(int(m.metadata['params'][0]['max'])+1) if recipes is None else recipes
        start = len(results)
        for i in recipes:
            scene(i,4,True)
            scene(i,4,True,.5)
            scene(i,4,True,.5,True)
            scene(i,4,True,.5,True,True)
            scene(i,4,True,.5,True,True,True)
            scene(i,4,True,.5,True,True,True,macros=True)
        worst = max(results[start:],key=lambda row: row[2])
        print("  CPU worst of %d automation scenes: %s mean %d max %d" %
              (len(results)-start,*worst))
        # The browser trigger registers a held key, then the first render
        # dispatches simultaneous drum hits inside the audio callback.
        m.audio("voice_reset", [voice])
        m.apply_defaults([voice])
        m.set_param([voice], 130, 2)
        m.instructions = 0
        m.count_instructions = True
        m.note_on(voice, 60, 100)
        m.render(voice)
        m.count_instructions = False
        results.append(('preview start', m.instructions, m.instructions))
        print('  CPU preview start:', m.instructions)
        m.note_off(voice, 60)

        # CE masks interrupts throughout the roll, each Sound metadata
        # rebuild and the final parameter batch. Count plugin work only.
        m.patch_sets.clear()
        m.instructions = 0
        m.count_instructions = True
        m.audio("randomize_patch", [m.host_patch, 1234])
        for pid, _, _, _ in m.patch_sets:
            if m.metadata['params'][pid]['invalidates_metadata']:
                m.create_metadata()
        for pid in m.metadata['params']:
            m.set_param([voice], pid, m.patch_values[pid])
        m.count_instructions = False
        results.append(('random kit + editor refresh', m.instructions, m.instructions))
        print('  CPU random kit including editor refresh:', m.instructions)
    finally:
        m.count_instructions = False
        m.uc.hook_del(hook)
        m.uc.ctl_flush_tb()
    return results, m.stack_high_water()
