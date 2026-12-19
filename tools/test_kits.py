"""Sanity checks for the bank and its audition arrangements."""
import hashlib
import json
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from catalogue import Renderer, rows
from drms_params import PATCH_KEYS, page_ids
from make_patches import BUILD, KITS, decode, encode, load
from psyn_emu import Machine, firmware_params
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


def check_editor(data):
    """CE rebuilds metadata on a Sound write and rereads rows on section entry."""
    m=Machine(str(BUILD/'DRMS.psyn'))
    initial=m.create_metadata(0)  # loader can prime without a patch
    voice=m.create_voice(0)
    m.apply_defaults([voice])
    triggers={i for i,p in initial['params'].items() if p['invalidates_metadata']}
    assert triggers==set(range(0,90,10)), f'wrong editor refresh triggers: {triggers}'
    live=m.arena.used()

    def select(pid,sound):
        m.patch_values[pid]=sound
        if pid in triggers:
            m.audio_context=True  # including randomization under the interrupt guard
            try:
                m.create_metadata()
            finally:
                m.audio_context=False
        m.set_param([voice],pid,sound)
        assert m.arena.used()==live and not m.forbidden_calls and not m.violations
        assert m.metadata['macros']==initial['macros'] and m.metadata['flat']==initial['flat']

    def check_labels():
        for slot in range(9):
            sound=int(m.patch_values[10*slot])
            ids=[pid for kind,pid in m.metadata['flat'][slot]['elements']]
            assert ids==page_ids(slot)
            labels=[m.metadata['params'][i]['name'] for i in ids[:3]]
            assert labels==[*data[sound][2:4],data[sound][5]], (slot,sound,labels)
            assert all(0<len(label)<=18 for label in labels)
            assert len({m.metadata['params'][i]['name'] for i in ids})==len(ids)
            assert [m.format_param(i,m.metadata['params'][i]['default']) for i in ids[:3]]==['50 %']*3

    m.note_on(voice,60,114)
    for sound in range(len(data)):
        select(10*(sound%9),sound)
        check_labels()
        if sound==0:
            assert any(m.render(voice)[0])
    # Replay the nine invalidations from a single Randomize Patch batch.
    before=m.patch_values.copy()
    m.patch_sets.clear()
    m.audio('randomize_patch',[m.host_patch,731])
    rolled=m.patch_values.copy()
    m.patch_values.update(before)
    for pid,_,value,_ in m.patch_sets:
        if pid in triggers:
            select(pid,value)
        else:
            m.patch_values[pid]=value
    assert m.patch_values==rolled
    check_labels()
    # Reopen a saved roll after switching to a different kit.
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/'Kit.patch'
        path.write_bytes(encode(m.metadata,{PATCH_KEYS[i]:x for i,x in rolled.items()}))
        saved=decode(path,firmware_params(m.metadata))
        m.apply_defaults([voice])
        m.create_metadata()
        check_labels()
        load(m,voice,saved)
        m.create_metadata()
        check_labels()
        assert np.allclose(saved[:-1],[rolled[i] for i in range(148)])
    m.destroy_voice(voice)
    print(f'Kit editor: {len(data)} label triples, random kit and reload, no plugin allocations on refresh')


def check_random(data):
    """Run the real ARM button callback, then save and replay a generated kit."""
    from catalogue import TYPES
    roles = ('kick','snare','hat','open-hat','clap vocal','conga cowbell shaker',
             'ride cymbal texture','rim click zap','tom pluck bell stab')
    m=Machine(str(BUILD/'DRMS.psyn'))
    m.create_metadata()
    voice=m.create_voice(0)
    params=firmware_params(m.metadata)
    m.apply_defaults([voice])
    # Even a muted, heavily filtered source with the wrong chokes must be replaced.
    for p in range(90):
        m.patch_values[p]=params[p]['min']
    m.patch_values.update({130:39, 91:.2, 94:.4, 132:.6, 134:1, 145:.75, 146:1.125, 147:1.25})
    keep={p:m.patch_values[p] for p in (*range(90,112), *range(131,136), *range(145,148))}

    def roll(seed):
        m.patch_sets.clear()
        m.audio('randomize_patch',[m.host_patch,seed])
        v=m.patch_values
        assert v[130]==1 and all(v[p]==x for p,x in keep.items()), 'master or Preview'
        sounds=[]
        for slot,role in enumerate(roles):
            p=slot*10
            sound=int(v[p])
            assert v[p]==sound and 0<=sound<len(data)
            assert TYPES[int(data[sound][1])] in role.split(), (seed,slot,sound)
            assert v[p+4]==0 and .45<=v[p+6]<=1 and v[p+8]==.5
            assert v[p+9]=={2:4,3:3}.get(slot,0)
            if slot<2:
                assert v[p+7]==0 and v[p+6]>=.84 and abs(v[p+3])<=.13
            sounds.append(sound)
        assert len(set(sounds))==9 and v[83]==0
        assert all(.75<=v[i]<=1.25 for i in range(136,145))
        assert len({v[i] for i in range(136,145)})>1
        return tuple(sounds)

    def attack(values,key):
        load(m,voice,values)
        m.note_on(voice,key,114)
        x=np.hstack([m.render(voice) for _ in range(32)])
        assert np.isfinite(x).all() and .005<abs(x).max()<1
        return x

    def current():
        return [m.patch_values[i] for i in range(len(params)-1)]+[1]

    first=roll(1234)
    snapshot=m.patch_values.copy()
    decks=set()
    heard=set()
    for seed in (*range(256),0xffffffff):
        deck=roll(seed)
        decks.add(deck)
        for sound,key in zip(deck[:2],(60,62)):
            if sound not in heard:
                attack(current(),key)
                heard.add(sound)
    assert heard=={i for i,row in enumerate(data) if TYPES[int(row[1])] in ('kick','snare')}
    assert len(decks)==257 and set().union(*decks)==set(range(len(data)))
    assert roll(1234)==first and m.patch_values==snapshot

    # CE saves actual values, not a seed. Exercise the firmware nanopb decoder.
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/'Keeper.patch'
        path.write_bytes(encode(m.metadata,{PATCH_KEYS[i]:x for i,x in snapshot.items()}))
        saved=decode(path,params)
        assert np.allclose(saved[:-1],[snapshot[i] for i in range(len(params)-1)])
        for key in (60,62):
            assert np.array_equal(attack(current(),key),attack(saved,key))
    m.destroy_voice(voice)
    assert not m.violations and not m.forbidden_calls
    print('257 distinct random kits, full catalogue coverage, kick/snare roles and saved attacks verified')


def check_character(data):
    # Listen for colour rather than extra gain. Isolate each edit at the
    # authored knob positions, tuning, local decay and pitch envelope.
    ids={row[0]:i for i,row in enumerate(data)}
    from kits import PHRASES
    changes=[]
    gestures=set()
    for morph in (False,True):
        with Renderer(morph) as renderer:
            for name,(deck,mix) in KITS.items():
                if bool(mix.get('Knob Mode'))!=morph:
                    continue
                settings={**pitch_settings(name,deck),**mix}
                for slot,sound in enumerate(deck,1):
                    def get(key,default=.5):
                        return settings.get(f'{slot} {key}',default)
                    c=get('Knob C',1)-.5
                    if c==.5:
                        continue
                    def hit(value):
                        return renderer.hit(ids[sound],get('Knob A'),get('Knob B'),get('Tune',0),
                                            get('Decay'),(get('Pitch Env',1)-1)*12,get('Pitch Decay',12),c=value)
                    a,b=hit(.5),hit(c)
                    db=20*np.log10(np.linalg.norm(b)/np.linalg.norm(a))
                    assert abs(db)<3 and not np.array_equal(a,b),(name,sound,c,db)
                    changes.append(db)
                    if name in PHRASES:
                        gestures.add(data[ids[sound]][5])
    assert gestures=={row[5] for row in data}, 'Hybrids must cover all third controls'
    print(f'{len(changes)} character edits: isolated energy {min(changes):+.2f} to {max(changes):+.2f} dB')


def check_bank():
    from kits import PREVIEWS, SHOWCASE
    # These positions are stored in user patches. Testing sets alone
    # misses a permutation of the eight hybrid previews.
    assert hashlib.sha256('\n'.join(PREVIEWS[:46]).encode()).hexdigest()==(
        '9b370e1a90328786febe042eae26e7879606d6c27c071985e828dab9a700ad12'
    ), '0.10 preview IDs changed'
    assert len(KITS)==46, f'expected 46 kits, found {len(KITS)}'
    old=[[name,KITS[name][0],SHOWCASE[name][2:]] for name in PREVIEWS[:38]]
    assert hashlib.sha256(json.dumps(old).encode()).hexdigest()==(
        'e3bd4598c7096f99522f479d95bef5dacbed5a50d964505e545587cc299112d0'
    ), '0.8 preview IDs, lineups, tempos or rhythms changed'
    assert KITS['808']==([],{}), '808 must equal Init'
    for name in PREVIEWS[1:]:
        values=[x for key,x in KITS[name][1].items() if key.endswith(' Knob C')]
        assert len(values)>=(5 if name in PREVIEWS[38:] else 2),name
        assert all(.5<=x<=1.5 and x!=1 for x in values), name


def test():
    check_bank()
    from kits import SHOWCASE, steps
    data=rows()
    check_character(data)
    check_editor(data)
    check_random(data)
    catalogue=[r[0] for r in data]
    assert set(SHOWCASE)==set(KITS)
    assert len(set(k.lower() for k in KITS))==46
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
    from kits import PREVIEWS, PHRASES
    legacy = {s for kit in PREVIEWS[:32] for s in decks[kit]}
    originals = {s for kit in PREVIEWS[32:38] for s in decks[kit]}
    assert set(PHRASES)==set(PREVIEWS[38:])
    for name,notes in PHRASES.items():
        assert len(notes)==sum(9 in cell for cell in steps(name)), name
        assert all(0<n<60 or 72<n<128 for n in notes), name
        assert set(decks[name]) & legacy and set(decks[name]) & originals, name
    assert legacy==set(catalogue[:100]) and originals==set(catalogue[100:])
    check_pitch(catalogue,decks)
    for a,b in combinations(decks,2):
        assert sum(x!=y for x,y in zip(decks[a],decks[b]))>=5,(a,b)
    print(f'{len(KITS)} kit lineups checked; {len(patterns)} new demo grooves')


if __name__=='__main__':
    test()
