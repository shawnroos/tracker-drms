"""Encode with the host codec, decode with Tracker CE, play the decoded parameters."""
import hashlib
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

import patch_codec as codec
from drms_params import PATCH_KEYS
from catalogue import rows
from psyn_emu import Machine, firmware_deserialize, firmware_params

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'patches'))
from kits import KITS, PREVIEWS, SHOWCASE, melody, steps
from pitch import pitch_settings

BUILD = ROOT/'build'
OUT = BUILD/'patches'


def encode(meta, changes):
    p = codec.new_message('Patch')
    p['instrumentTypeId'] = 701
    params = firmware_params(meta)
    assert not changes.keys() - set(PATCH_KEYS)
    for key,spec in zip(PATCH_KEYS,params,strict=True):
        entry = codec.new_message('Param')
        entry['value'] = float(changes.get(key,spec['default']))
        p['params'].append(entry)
    for i,m in meta['macros'].items():
        target = p['macros'][i]
        target.update(name=m['name'],bipolar=m['bipolar'],modifiersCount=len(m['modifiers']))
        for k,(pid,amount) in enumerate(m['modifiers']):
            target['modifiers'][k].update(paramId=pid,amount=amount)
    p['macros'][6]['name']='Velocity'
    p['macros'][7]['name']='Pressure'
    p['sequencer']=codec.default_sequencer()
    return codec.encode_patch(p)


def decode(path, params):
    result = subprocess.run([BUILD/'host/patch_decode',path],capture_output=True,text=True)
    if result.returncode:
        if result.returncode != 1 or 'error=' not in result.stdout:
            raise RuntimeError(result.stderr or result.stdout)
        raise ValueError('nanopb rejected file')
    fields = dict(line.split('=',1) for line in result.stdout.splitlines())
    if int(fields['instrumentTypeId'])!=701 or int(fields['params_count'])!=len(params):
        raise ValueError('wrong engine or parameter count')
    for i,axis in enumerate('ABC'):
        if fields[f'macro.{3+i}'].split('|')[:4]!=['Kit '+axis,'1','1',f'{145+i}:1']:
            raise ValueError(f'M{4+i} must control bipolar Kit {axis}')
    stored=[]
    for i,spec in enumerate(params):
        present,x=fields[f'param.{i}'].split(',')
        value=float(x)
        if present!='1' or not spec['min']<=value<=spec['max'] or (spec.get('is_enum') and not value.is_integer()):
            raise ValueError('invalid parameter: '+spec['name'])
        stored.append(value)
    ok, values, notes = firmware_deserialize(params,stored,True)
    if not ok or notes:
        raise ValueError(str(notes))
    return values


def load(m, voice, values):
    m.audio('voice_reset',[voice])
    for pid,x in enumerate(values[:-1]):
        m.set_param([voice],pid,x)


def pattern(m, voice, values, name, folder=BUILD):
    load(m,voice,values)
    # Each cell is a sixteenth note. Quantise the absolute clock, not
    # the interval, so fractional blocks don't accumulate across the bar.
    bpm=SHOWCASE[name][2]
    keys=(60,62,64,65,67,69,71,72)
    phrase=melody(name)
    blocks=[]
    for step,slots in enumerate(steps(name)):
        for slot in slots:
            note=next(phrase) if slot==9 else keys[slot-1]
            velocity=90 if slot==3 else 114
            m.note_on(voice,note,velocity)
        end=round((step+1)*44100*15/(128*bpm))
        while len(blocks)<end:
            blocks.append(m.render(voice))
    audio=np.hstack(blocks).T
    peak=np.max(abs(audio))
    failures = m.violations + m.forbidden_calls
    if not .01<peak<1 or failures:
        raise ValueError((name,peak,failures[:2]))
    if folder==BUILD:
        print(f'{name}: {len(values)} params, ARM pattern peak {peak:.3f}')
    # Avoid a click at the end of the audition clip.
    audio[-441:]*=np.linspace(1,0,441)[:,None]
    with wave.open(str(folder/(name+'.wav')),'wb') as wav:
        wav.setparams((2,2,44100,0,'NONE',''))
        wav.writeframes((audio*32767).astype('<i2').tobytes())
    return blocks


def verify_preview(m, voice, params, name, changes, regular, expected):
    setting = PREVIEWS.index(name)+2
    path = OUT/'Previews'/(name+'.patch')
    data = encode(m.metadata, {**changes, 'Preview':setting})
    path.write_bytes(data)
    values = decode(path, params)
    assert codec.encode_patch(*codec.decode_patch(data)) == data
    assert regular[130] == 1 and values == regular[:130]+[setting]+regular[131:]
    assert m.format_param(130, setting) == name and m.format_param(130,1) == 'Off'
    load(m,voice,values)
    m.note_on(voice,60,100)
    for block, reference in enumerate(expected):
        if m.render(voice) != reference:
            raise ValueError(f'{name}: preview differs from manual hits at block {block}')
    assert not (m.audio('voice_handles_any_note',[voice]) & 255)
    assert not m.violations and not m.forbidden_calls


def check_previous_bank(meta, authored):
    # Undo the intentional 0.10 macro changes and 0.9 character edits.
    # The complete legacy files must still match the 0.8 archive.
    digest=hashlib.sha256()
    for name in PREVIEWS[:38]:
        neutral={k:v for k,v in authored[name].items() if not k.endswith(' Knob C')}
        for preview in (1,PREVIEWS.index(name)+2):
            patch,tail=codec.decode_patch(encode(meta,{**neutral,'Preview':preview}))
            assert [p['value'] for p in patch['params'][145:148]]==[1,1,1]
            del patch['params'][145:148]
            for i,(label,pid) in enumerate((('Slot 1 A',1),('Slot 2 A',11),('Grip',133)),3):
                patch['macros'][i]['name']=label
                patch['macros'][i]['modifiers'][0]['paramId']=pid
            digest.update(codec.encode_patch(patch,tail))
    assert digest.hexdigest()=='65df8e837b056be45f552c6619a71911e2cf39872dab474437736ae2a34dfebc'
    print('76 legacy patches match 0.8 after reverting the macros and centring the third knobs')


def main():
    (OUT/'Previews').mkdir(parents=True,exist_ok=True)
    m=Machine(str(BUILD/'DRMS.psyn'))
    m.create_metadata()
    params=firmware_params(m.metadata)
    names={row[0]:i for i,row in enumerate(rows())}
    authored={}
    neutral_dir=BUILD/'neutral'
    neutral_dir.mkdir(exist_ok=True)
    for name,(sounds,overrides) in KITS.items():
        assert len(sounds)==(0 if name=='808' else 9)
        changes={f'{i} Sound':names[s] for i,s in enumerate(sounds,1)}
        changes.update(pitch_settings(name, sounds))
        changes.update(overrides)
        authored[name]=changes
        data=encode(m.metadata,changes)
        dest=OUT/(name+'.patch')
        dest.write_bytes(data)
        values=decode(dest,params)
        assert np.allclose(values,[changes.get(key,p['default']) for key,p in zip(PATCH_KEYS,params,strict=True)])
        assert codec.encode_patch(*codec.decode_patch(data))==data
        voice=m.create_voice(0)
        reference = pattern(m,voice,values,name)
        verify_preview(m,voice,params,name,changes,values,reference)
        if name!='808':
            neutral=values.copy()
            neutral[136:145]=[1.]*9
            before=pattern(m,voice,neutral,name,neutral_dir)
            a,b=np.asarray(before),np.asarray(reference)
            ratio=np.linalg.norm(b)/np.linalg.norm(a)
            if abs(20*np.log10(ratio))>1 or np.linalg.norm(b/ratio-a)<.1*np.linalg.norm(a):
                raise ValueError(f'{name}: excessive level shift or negligible change from centre')
        m.destroy_voice(voice)
    check_previous_bank(m.metadata,authored)
    print(f'{len(KITS)} ARM previews match manual gallery playback sample for sample')
    bad=BUILD/'bad.patch'
    for blob in (data[:5], encode(m.metadata,{'1 Sound':1234})):
        bad.write_bytes(blob)
        try:
            decode(bad,params)
        except ValueError as e:
            print('Caught:',e)
        else:
            raise AssertionError('broken patch accepted')
    bad.unlink()
    if codec.roundtrip(ROOT/'third_party/tracker-ce/sd-card/System/Synths/Patches'):
        raise ValueError('factory roundtrip')


if __name__=='__main__':
    main()
