"""Inject one defect per build, in temporary files only. Compile errors never count."""
import copy
import os
import subprocess
import tempfile
from pathlib import Path

from drms_params import compare
from psyn_emu import Machine

ROOT = Path(__file__).resolve().parents[1]
HOST = ROOT/'build/host'
CHANGES = {
    'kit': [
        ('note>=60', 'note>60', 'note 60'),
        ('note<=72', 'note<72', 'note 72'),
        ('0,0,1,1,2,3', '0,0,1,2,2,3', 'note 63'),
        ('0.03162278f', '0.f', 'velocity floor'),
        ('v*v);', 'v);', 'velocity curve'),
        ('velocity<=0', 'velocity<0', 'invalid hit ignored'),
        ('p.chokes>0', 'false', 'choke within 3 ms'),
        ('lane.Owner().slot==p.chokes-1', 'lane.Owner().slot==p.chokes', 'non-transitive'),
        ('hit.slot!=8 || owner.note==hit.note','true','four pitched notes'),
        ('owner.note==hit.note','false','same pitch retriggers'),
        ('lane.Score()<quietest->Score()', 'lane.Score()>quietest->Score()', 'quietest tom stolen'),
        ('lane.serial<quietest->serial', 'lane.serial>quietest->serial','oldest tie'),
        ('age*kBlockSamples<882','false','recent hits protected'),
        ('fadeSamples=8*','fadeSamples=16*','choke within 3 ms'),
        ('!SameOwner(current, hit)', 'false', 'fresh stolen owner'),
        ('p.pitch_env,p.pitch_decay_ms', '0,p.pitch_decay_ms','pitch routed to slot'),
        ('const HitData next = pending;', 'HitData next = pending; next.input.pitch_decay_ms = 1;', 'queued pitch latched'),
        ('pending = hit;', 'pending = {};','queued hit retains strike parameters'),
        ('p.sound,0,int', '0,0,int', 'selected recipe after retrigger'),
        ('dst[i] += x;', 'dst[i] += 0;', 'same-step hits retained'),
    ],
    'fx': [
        ('filter<.5f?lp:hp','hp','low pass'),
        ('filter<.5f?lp:hp','lp','high pass'),
        ('move(amount,slot.drive)', 'move(amount,1)', 'dry drive send'),
        ('if(x!=0 && drive && amount)', 'if(false)', 'overdrive plateau'),
        ('x*1.22f','x*.5f','tape rounds peaks'),
        ('12.5f*x','2.f*x','fuzz squares quiet signal'),
        ('Limit(x*reduction*makeup)', 'x*reduction*makeup', 'wet ceiling'),
        ('return Limit(x*reduction*makeup)', 'return Limit(x*makeup)', 'kick ducks wet hat'),
        ('std::fabs(dryL+wetL)', 'std::fabs(wetL)', 'kick ducks wet hat'),
        ('move(send,slot.squash)', 'move(send,1)', 'dry kick unchanged'),
        ('panL=slot.pan==1 ? 0', 'panL=slot.pan==1 ? 1','pan isolation'),
        ('volume*dryL','dryL','master volume'),
        ('strength=x*(2-x);','strength=0;', 'gain reduction'),
        ('wetBus[1][i]+=x*wetR;', 'wetBus[1][i]+=0;', 'parallel send'),
        ('send ? wetBus : out', 'out', 'kick ducks wet hat'),
    ],
}


def run(directory, suite, source):
    header=directory/f'drms_{suite}.h'
    header.write_text(source)
    exe=directory/'probe'
    command=[os.getenv('HOST_CXX','clang++'),'-std=c++20','-O0',
             '-fsanitize=address,undefined','-DTEST','-DPLAITS_SAMPLE_RATE=44100.0f',
             '-DPLAITS_SAMPLE_RATE_IS_EXACT','-I',directory,'-I',ROOT/'src',
             '-isystem',ROOT/'third_party/mi',ROOT/f'host/test_{suite}.cpp',
             *sorted((HOST/'mi').rglob('*.o')),'-o',exe]
    subprocess.run(command,check=True)
    return subprocess.run([exe],text=True,capture_output=True,timeout=20)


def main():
    caught=0
    for suite,mutations in CHANGES.items():
        with tempfile.TemporaryDirectory() as tmp:
            source=(ROOT/f'src/drms_{suite}.h').read_text()
            baseline=run(Path(tmp),suite,source)
            if baseline.returncode or '0 failures' not in baseline.stdout:
                raise RuntimeError(baseline.stdout+baseline.stderr)
            for needle,replacement,expected in mutations:
                if source.count(needle)!=1 or needle==replacement:
                    raise RuntimeError('ambiguous mutation: '+needle)
                result=run(Path(tmp),suite,source.replace(needle,replacement))
                if result.returncode!=1 or not any('FAIL ' in line and expected in line
                                                    for line in result.stdout.splitlines()):
                    raise RuntimeError(f'{needle}: {result.stdout[:500]} {result.stderr[:300]}')
                caught+=1
                print('Caught',suite,needle,'=>',replacement,flush=True)

    machine=Machine(str(ROOT/'build/DRMS.psyn'))
    machine.create_metadata()
    params=machine.metadata['params']
    if compare(params):
        raise RuntimeError('baseline metadata mismatch')
    for index,key,value in [(0,'max',98),(9,'default',4),(90,'name','Scale'),(111,'min',1)]:
        broken=copy.deepcopy(params)
        broken[index][key]=value
        if len(compare(broken))!=1:
            raise RuntimeError(f'metadata mutant survived: {index} {key}')
        caught+=1
    print(f'Caught {caught} mutations ({caught-4} compiled, 4 metadata)')


if __name__=='__main__':
    main()
