"""Sanity checks for the bank and its audition arrangements."""
from itertools import combinations

from make_patches import KITS, rows


def test():
    assert len(KITS)==32, f'expected 32 kits, found {len(KITS)}'
    from kits import SHOWCASE, steps
    catalogue=[r[0] for r in rows()]
    assert set(SHOWCASE)==set(KITS)
    assert len(set(k.lower() for k in KITS))==32
    decks={}
    patterns=set()
    for name,(sounds,settings) in KITS.items():
        group,description,bpm,groove=SHOWCASE[name]
        assert group and description and 60<=bpm<=180
        assert name.isascii() and name.replace(' ','').isalnum() and len(name)<=16
        deck=sounds or catalogue[:9]
        assert len(set(deck))==len(deck)==9 and set(deck)<=set(catalogue),name
        decks[name]=deck
        sequence=list(steps(name))
        assert 12<=len(sequence)<=16 and all(0<len(row)<=4 for row in sequence),name
        assert set(range(1,10))=={slot for row in sequence for slot in row},name
        if name not in ('808','909','606','Metal','Texture'):
            assert len(settings)>=6 and groove not in patterns,name
            patterns.add(groove)
    assert {sound for deck in decks.values() for sound in deck}==set(catalogue)
    for a,b in combinations(decks,2):
        assert sum(x!=y for x,y in zip(decks[a],decks[b]))>=5,(a,b)
    print(f'{len(KITS)} kit lineups checked; {len(patterns)} new demo grooves')


if __name__=='__main__':
    test()
