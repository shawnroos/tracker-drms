"""Check the exact archive and exercise the documented install on mock cards."""
import hashlib
import re
import shlex
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, BadZipFile

from psyn_emu import Machine
from make_patches import ROOT, BUILD, KITS

VERSION = (ROOT/'VERSION').read_text().strip()
NAME = f'DRMS-{VERSION}.zip'
SYNTH = 'System/Synths/DRMS.psyn'
PATCHES = 'System/Synths/Patches/DRMS/'
EXPECTED_KITS = 46


def validate(path):
    if len(KITS)!=EXPECTED_KITS:
        raise ValueError('incomplete bank')
    with ZipFile(path) as z:
        expected = {SYNTH,'INSTALL.md','LICENSE'}
        expected.update(PATCHES+k+'.patch' for k in KITS)
        expected.update(PATCHES+'Previews/'+k+'.patch' for k in KITS)
        if sorted(z.namelist()) != sorted(expected):
            raise ValueError('missing, extra or duplicate file')
        for entry in expected:
            base = Path(entry).name
            source = (BUILD/'patches'/entry[len(PATCHES):] if entry.startswith(PATCHES) else
                      BUILD/base if entry == SYNTH else ROOT/base)
            if not z.read(entry) or z.read(entry)!=source.read_bytes():
                raise ValueError('payload mismatch: '+entry)


def test(path):
    validate(path)
    with TemporaryDirectory() as tmp:
        base = Path(tmp)
        with ZipFile(path) as z:
            docs = z.read('INSTALL.md').decode()
            content = {name:z.read(name) for name in z.namelist()}
        # 0.10.1 is a DSP fix. Pin all 92 payloads, not just the first
        # 38 lineups or a comparison against the same build directory.
        bank = b''.join(content[k] for k in sorted(content) if k.endswith('.patch'))
        if hashlib.sha256(bank).hexdigest() != '0f5494baecd51dd467cbc2839eaf89b276ae64f6be8d71188b7f32d39ae522b8':
            raise ValueError('factory patches differ from the 0.10.0 archive')
        if f'{2*EXPECTED_KITS} supplied .patch files' not in docs:
            raise ValueError('uninstall count does not match the bank')
        commands = re.findall(r'^unzip .*$',docs,re.M)
        if len(commands)!=2:
            raise ValueError('expected install and update commands')
        card = base/'Mock SD'
        card.mkdir()
        user = card/PATCHES/'My Kit.patch'
        user.parent.mkdir(parents=True)
        user.write_bytes(b'user patch')
        for i,cmd in enumerate(commands):
            args=shlex.split(cmd)
            if args!=['unzip','-o' if i else '-n',NAME,'System/*','-d','$CARD']:
                raise ValueError('unexpected install syntax')
            args[2]=str(path)
            args[-1]=str(card)
            subprocess.run(args,check=True,stdout=subprocess.DEVNULL)
            assert user.read_bytes()==b'user patch'
            for name,data in content.items():
                if name.startswith('System/'):
                    assert (card/name).read_bytes()==data
            if not i:
                (card/SYNTH).write_bytes(b'previous version')
                subprocess.run(args,check=True,stdout=subprocess.DEVNULL)
                assert (card/SYNTH).read_bytes()==b'previous version'

        m=Machine(str(card/SYNTH))
        m.create_metadata()
        voice=m.create_voice(0)
        m.apply_defaults([voice])
        m.note_on(voice,60,127)
        left,_=m.render(voice)
        assert max(map(abs,left))>.001 and len(m.metadata['params'])==148
        m.destroy_voice(voice)
        assert not m.violations and not m.forbidden_calls

        broken=base/'broken.zip'
        for bad in ({k:v for k,v in content.items() if k!='INSTALL.md'},
                    {**content,SYNTH:b'corrupt'}, {**content,'../unsafe':b'bad'},
                    {**content,PATCHES+'808.patch':b''},
                    {**content,PATCHES+'Previews/808.patch':content[PATCHES+'808.patch']}):
            with ZipFile(broken,'w') as z:
                for name,data in bad.items():
                    z.writestr(name,data)
            try:
                validate(broken)
            except (ValueError,BadZipFile):
                continue
            raise AssertionError('bad release was accepted')
    print('Verified archive, two install modes, ARM playback and five invalid bundles')


if __name__=='__main__':
    test(ROOT/'dist'/NAME)
