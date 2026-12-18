"""Measure the MIDI burst and render together, including cold starts."""
from unicorn import UC_HOOK_BLOCK

LIMIT = 1741497 * .6 / 2


def measure(m, voice, models):
    results = []
    m.apply_defaults([voice])
    for slot in range(9):
        m.set_param([voice], slot*10+9, 0)
    for pid in (91, 92):
        m.set_param([voice], pid, 1)
    hook = m.uc.hook_add(UC_HOOK_BLOCK, m._on_block, begin=m.arena_base,
                         end=m.arena_base + 1920 * 1024)
    m.uc.ctl_flush_tb()
    m.reset_stack_watermark()

    def scene(ids):
        m.audio("voice_reset", [voice])
        for i in range(9):
            m.set_param([voice], 10*i+8, .85)
            m.set_param([voice], 10*i+1, .5)
        for i, sound in enumerate(ids):
            m.set_param([voice], 10*i, sound)
        counts = []
        m.count_instructions = True
        for block in range(8):
            m.instructions = 0
            if block == 2 and len(ids) == 4:
                for i in range(9):
                    m.set_param([voice], 10*i+8, .84 if i % 2 else .14)
                    m.set_param([voice], 10*i+1, .73)
            if block in (0, 4):
                for note in (60, 62, 64, 65)[:len(ids)]:
                    m.note_on(voice, note, 127)
            m.render(voice)
            counts.append(m.instructions)
        m.count_instructions = False
        row = (str(ids), sum(counts)//len(counts), max(counts))
        results.append(row)
        print("  CPU %-21s mean %d max %d" % row)
        return row[-1]

    try:
        worst = max(models, key=lambda i: scene([i]))
        # Exercise each model at full polyphony. Prime all four lanes
        # with a different oscillator so the last row includes model resets.
        for i in models:
            if i != worst:
                scene([i]*4)
        scene([worst]*4)
    finally:
        m.uc.hook_del(hook)
        m.uc.ctl_flush_tb()
    return results, m.stack_high_water()
