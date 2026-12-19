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
        ('amount<0 ? base : 1-base','1-base','relative kit sweep'),
        ('i<local.size()', 'i+1<local.size()', 'relative kit sweep'),
        ('local[index]=value;', '', 'relative kit sweep'),
        ('slots[index].*knob=Map(value);','slots[index].*knob=value;', 'edit local under macro'),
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
        ('expression.Apply(recipe,hit.input,note,velocity)', 'KnobOffsets{}','Touch response'),
        ('engine.SetKnobs(current.offset.A(a),current.offset.B(b),c);', '', 'live knobs under expression'),
        ('hit.input.knob_c=p.c;', '', 'third knob at strike'),
        ('c != settings.c', 'false', 'third knob live'),
        ('dst[i] += x;', 'dst[i] += 0;', 'same-step hits retained'),
    ],
    'random': [
        ('Pick<T::kKick>(rng)', 'Pick<T::kHat>(rng)', 'missing kick on C5'),
        ('Pick<T::kSnare>(rng)', 'Pick<T::kClap>(rng)', 'missing snare on D5'),
        ('psyn::Rng rng(seed)', 'psyn::Rng rng(1)', 'kick/snare pair coverage'),
        ('write(pitch,1+depth/12)', 'write(pitch,1)', 'missing anchor pitch drop'),
        ('params::table[params::previewId].initial', '2', 'Preview intercepts C5'),
    ],
    'original': [
        ('wires=b*(.4f+.6f*b)', 'wires=0', 'wire buzz survives damping'),
        ('progress*(1+9*b)', 'progress', 'Throw separates collisions'),
        ('.49f-.37f*a', '.49f', 'ride dome'),
        ('if (local>=gap && !bounced_)', 'if (false)', 'second latch contact'),
        ('(1-b)*(1-b)*1800/k', '1800.f/k', 'palm damping'),
        ('strum<0 ? top-i : i', 'i', 'strum direction'),
        ('2.244924f', '2.f', 'ninth opens'),
    ],
    'fx': [
        ('curve.Update(drive,rate);', '', 'shared drive slew'),
        ('filter<.5f?lp:hp','hp','low pass'),
        ('filter<.5f?lp:hp','lp','high pass'),
        ('Slew(amount,slot.drive,rate)', 'Slew(amount,1,rate)', 'dry drive send'),
        ('if(!x || !drive || !amount)', 'if(true)', 'overdrive plateau'),
        ('x*1.22f','x*.5f','tape rounds peaks'),
        ('12.5f*x','2.f*x','fuzz squares quiet signal'),
        ('Limit(x*reduction*makeup)', 'x*reduction*makeup', 'wet ceiling'),
        ('return Limit(x*reduction*makeup)', 'return Limit(x*makeup)', 'kick ducks wet hat'),
        ('Magnitude(dryL+wetL)', 'Magnitude(wetL)', 'kick ducks wet hat'),
        ('Slew(send,slot.squash,rate)', 'Slew(send,1,rate)', 'dry kick unchanged'),
        ('panL=slot.pan==1 ? 0', 'panL=slot.pan==1 ? 1','pan isolation'),
        ('volume*dryL','dryL','master volume'),
        ('if(knee)', 'if(false)', 'rounded bus peaks'),
        ('trim=1+.19f*knee', 'trim=1', 'quiet detail'),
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
             '-I',ROOT/'build','-isystem',ROOT/'third_party/tracker-ce/synth-plugin-sdk/include',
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
    changes = [(0,'max',98),(9,'default',4),(90,'name','Scale'),(111,'min',1),
               (131,'default',2),(132,'default',1),(133,'min',0),
               (134,'default',1),(135,'default',1),
               (80,'invalidates_metadata',False),(1,'name','Knob A'),(12,'name','Click'),
               (136,'name','Knob C'),(136,'min',0),(144,'default',.5),
               (145,'min',0),(146,'name','Kit A'),(147,'default',.5)]
    for index,key,value in changes:
        broken=copy.deepcopy(params)
        broken[index][key]=value
        if len(compare(broken))!=1:
            raise RuntimeError(f'metadata mutant survived: {index} {key}')
        caught+=1
    print(f'Caught {caught} mutations ({caught-len(changes)} compiled, {len(changes)} metadata)')


if __name__=='__main__':
    main()
