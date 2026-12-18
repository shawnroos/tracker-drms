"""Stored parameter contract, independent of the C++ metadata builder."""
MODELS = (0,1,2,4,5,6,9,10,90)
SOUNDS = range(9)
FIELDS = ('Sound', 'Knob A', 'Knob B', 'Tune', 'Attack', 'Decay', 'Level', 'Pan', 'Filter', 'Chokes')
GOLDEN_PARAMS = []
for slot, sound in enumerate(SOUNDS):
    defaults = (sound, .5, .5, 0, 0, .5, 1, 0, .5, {2:4, 3:3}.get(slot, 0))
    for i, field in enumerate(FIELDS):
        GOLDEN_PARAMS.append((10*slot+i, f'{slot+1} {field}', -1 if i in (3,7) else 0,
                              {0:99, 9:9}.get(i,1), defaults[i]))
for i, name in enumerate(('Decay Scale','Squash','Drive','Volume')):
    GOLDEN_PARAMS.append((90+i,name,0,1,(.5,0,0,.5)[i]))
for i in range(18):
    GOLDEN_PARAMS.append((94+i, ('Squash' if i<9 else 'Drive')+f' {i%9+1}',0,1,1))

# A stored 1 is unison (the former Voice Sleep position); one unit = one octave.
for i in range(9):
    GOLDEN_PARAMS.append((112+2*i, f'{i+1} Pitch Env', 1, 5, 1))
    GOLDEN_PARAMS.append((113+2*i, f'{i+1} Pitch Decay', 1, 100, 12))


GOLDEN_PARAMS.append((130, 'Preview', 1, 33, 1))


def page(slot):
    if slot == 9:
        return [p[1] for p in GOLDEN_PARAMS[90:112]] + ['Preview']
    fields = list(FIELDS)
    fields[4:4] = ['Pitch Env', 'Pitch Decay']
    return [f'{slot+1} {field}' for field in fields]


def compare(params):
    return [f'{i}: {params.get(i)} != {name,lo,hi,value}'
            for i,name,lo,hi,value in GOLDEN_PARAMS
            if i not in params or tuple(params[i][k] for k in ('name','min','max','default'))
            != (name,lo,hi,value)]
