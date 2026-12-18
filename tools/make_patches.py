"""Encode with the host codec, decode with Tracker CE, play the decoded parameters."""
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

import patch_codec as codec
from catalogue import rows
from psyn_emu import Machine, firmware_deserialize, firmware_params

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'patches'))
from kits import KITS

BUILD = ROOT/'build'
OUT = BUILD/'patches'


def encode(meta, changes):
    p = codec.new_message('Patch')
    p['instrumentTypeId'] = 701
    params = firmware_params(meta)
    assert not changes.keys() - {x['name'] for x in params}
    for spec in params:
        entry = codec.new_message('Param')
        entry['value'] = float(changes.get(spec['name'],spec['default']))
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


def pattern(m, voice, values, name):
    m.audio('voice_reset',[voice])
    for pid,x in enumerate(values[:-1]):
        m.set_param([voice],pid,x)
    hits = [(60,64),(48,),(64,),(69,),(62,67,64),(65,),(60,64),(72,),
            (60,71,64),(53,),(64,69),(60,65),(62,67,64),(72,),(55,64),(59,65)]
    blocks=[]
    for step,notes in enumerate(hits):
        for n in notes:
            m.note_on(voice,n,90 if n==64 else 114)
        for _ in range(43):
            blocks.append(m.render(voice))
    audio=np.hstack(blocks).T
    peak=np.max(abs(audio))
    if not .01<peak<1 or m.violations:
        raise ValueError((name,peak,m.violations[:2]))
    print(f'{name}: {len(values)} params, ARM pattern peak {peak:.3f}')
    # Avoid a click at the end of the audition clip.
    audio[-441:]*=np.linspace(1,0,441)[:,None]
    with wave.open(str(BUILD/(name+'.wav')),'wb') as wav:
        wav.setparams((2,2,44100,0,'NONE',''))
        wav.writeframes((audio*32767).astype('<i2').tobytes())


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    m=Machine(str(BUILD/'DRMS.psyn'))
    m.create_metadata()
    voice=m.create_voice(0)
    params=firmware_params(m.metadata)
    names={row[0]:i for i,row in enumerate(rows())}
    for name,(sounds,overrides) in KITS.items():
        assert len(sounds)==(0 if name=='808' else 9)
        changes={f'{i} Sound':names[s] for i,s in enumerate(sounds,1)}
        changes.update(overrides)
        data=encode(m.metadata,changes)
        dest=OUT/(name+'.patch')
        dest.write_bytes(data)
        values=decode(dest,params)
        assert np.allclose(values,[changes.get(p['name'],p['default']) for p in params])
        assert codec.encode_patch(*codec.decode_patch(data))==data
        pattern(m,voice,values,name)
    m.destroy_voice(voice)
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
