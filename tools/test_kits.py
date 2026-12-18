"""Sanity checks for the bank and its audition arrangements."""
from itertools import combinations

import numpy as np
from catalogue import Renderer, rows
from make_patches import KITS
from pitch import ACCENTS, DROPS, STEADY, kit_drop, pitch_settings


def check_pitch(catalogue, decks):
    assert set(DROPS)==set(catalogue) and STEADY <= set(catalogue)
    assert all(set(overrides) <= set(decks[kit]) for kit,overrides in ACCENTS.items())
    assert not pitch_settings('808',decks['808'])
    # Test every distinct suggestion and kit-specific accent at home pitch.
    # A louder kick alone can win a comparison: keep the energy change small.
    with Renderer() as r:
        for i,sound in enumerate(catalogue):
            dry = r.hit(i)
            settings = {DROPS[sound]} | {kit_drop(k,sound) for k,deck in decks.items() if sound in deck}
            for depth,ms in settings - {None}:
                assert 0 < depth <= 48 and 1 <= ms <= 100
                bent = r.hit(i,pitch=depth,ms=ms)
                assert not np.array_equal(dry,bent),sound
                db = 20*np.log10(np.linalg.norm(bent)/np.linalg.norm(dry))
                assert abs(db) < 2, (sound,depth,ms,db)
    counts = [len(pitch_settings(k,d))//2 for k,d in decks.items() if k!='808']
    assert min(counts)>0
    print(f'{len(DROPS)} pitch suggestions, {sum(counts)} bent slots in {len(counts)} kits')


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
    check_pitch(catalogue,decks)
    for a,b in combinations(decks,2):
        assert sum(x!=y for x,y in zip(decks[a],decks[b]))>=5,(a,b)
    print(f'{len(KITS)} kit lineups checked; {len(patterns)} new demo grooves')


if __name__=='__main__':
    test()
