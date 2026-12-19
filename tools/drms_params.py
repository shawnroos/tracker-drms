"""Stored parameter contract, independent of the C++ metadata builder."""
MODELS = (0,1,2,4,5,6,9,10,90,100,110,118,126,134,138)
SOUNDS = range(9)
FIELDS = ('Sound', 'Knob A', 'Knob B', 'Tune', 'Attack', 'Decay', 'Level', 'Pan', 'Filter', 'Chokes')
GOLDEN_PARAMS = []
for slot, sound in enumerate(SOUNDS):
    defaults = (sound, .5, .5, 0, 0, .5, 1, 0, .5, {2:4, 3:3}.get(slot, 0))
    for i, field in enumerate(FIELDS):
        GOLDEN_PARAMS.append((10*slot+i, f'{slot+1} {field}', -1 if i in (3,7) else 0,
                              {0:141, 9:9}.get(i,1), defaults[i]))
for i, name in enumerate(('Decay Scale','Squash','Drive','Volume')):
    GOLDEN_PARAMS.append((90+i,name,0,1,(.5,0,0,.5)[i]))
for i in range(18):
    GOLDEN_PARAMS.append((94+i, ('Squash' if i<9 else 'Drive')+f' {i%9+1}',0,1,1))

# A stored 1 is unison (the former Voice Sleep position); one unit = one octave.
for i in range(9):
    GOLDEN_PARAMS.append((112+2*i, f'{i+1} Pitch Env', 1, 5, 1))
    GOLDEN_PARAMS.append((113+2*i, f'{i+1} Pitch Decay', 1, 100, 12))


GOLDEN_PARAMS.append((130, 'Preview', 1, 47, 1))


GOLDEN_PARAMS.extend([(131, 'Strokes', 1, 2, 1), (132, 'Touch', 0, 1, 0),
                      (133, 'Grip', -1, 1, 0), (134, 'Knob Mode', 0, 1, 0),
                      (135, 'Saturate', 0, 1, 0)])


# Old Voice Sleep On (1) is centre. Off (0) falls outside this range.
for i in range(9):
    GOLDEN_PARAMS.append((136+i, f'{i+1} Knob C', .5, 1.5, 1))

for i, axis in enumerate('ABC'):
    GOLDEN_PARAMS.append((145+i, f'Kit {axis}', .5, 1.5, 1))

# Preset authoring keys are stable, even when several drums display "Tone".
PATCH_KEYS = [row[1] for row in GOLDEN_PARAMS] + ['Voice Sleep']
DEFAULT_AXES = [('Punch','Click'), ('Snap','Shell'), ('Noise','Tone'), ('Noise','Tone'),
                ('Spread','Tone'), ('Tone','Detune'), ('Noise','Tone'), ('Ratio','Index'),
                ('Punch','Tone')]
DEFAULT_C = ['Weight','Rattle','Metal','Metal','Crowd','Ring','Metal','Feedback','Hollow']
SELECTORS = ['1 C5','2 D5','3 E5','4 F5','5 G5','6 A5','7 B5','8 C6','9 Pitched']


def page_ids(slot):
    if slot == 9:
        return list(range(0,90,10)) + [90,91,92,135,93,132,131,133,134,130,145,146,147]
    p = slot*10
    return [p+1,p+2,136+slot,p+3,112+2*slot,113+2*slot,p+4,p+5,p+6,p+7,p+8,103+slot,94+slot,p+9]


def page(slot):
    if slot == 9:
        return SELECTORS + ['Decay Scale','Squash','Drive','Saturate','Volume',
                            'Touch','Strokes','Grip','Knob Mode','Preview','Kit A','Kit B','Kit C']
    return [*DEFAULT_AXES[slot], DEFAULT_C[slot], 'Tune','Pitch Env','Pitch Decay','Attack','Decay',
            'Level','Pan','Filter','Drive Send','Squash Send','Chokes']


def compare(params):
    labels = {pid:name for s in range(10) for pid,name in zip(page_ids(s),page(s),strict=True)}
    return [f'{i}: {params.get(i)} != {labels[i],lo,hi,value}'
            for i,_,lo,hi,value in GOLDEN_PARAMS
            if i not in params or tuple(params[i][k] for k in ('name','min','max','default','invalidates_metadata'))
            != (labels[i],lo,hi,value,i in range(0,90,10))]