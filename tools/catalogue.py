"""Measure rendered recipes, not their parameter ranges."""
import hashlib
import itertools
import struct
import subprocess
from pathlib import Path

import numpy as np

EXE = Path(__file__).resolve().parents[1] / 'build/host/render_sound'
TYPES = 'kick snare clap hat open-hat tom cymbal cowbell rim conga bell pluck zap texture ride stab click shaker vocal'.split()


def rows():
    return [row.split('\t') for row in subprocess.check_output([EXE], text=True).splitlines()]


class Renderer:
    def __init__(self, morph=False):
        self.mode = 'morph' if morph else 'render'

    def __enter__(self):
        self.p = subprocess.Popen([EXE, self.mode], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        return self

    def __exit__(self, *_):
        self.p.stdin.close()
        if self.p.wait():
            raise RuntimeError('renderer failed')

    def hit(self, i, a=.5, b=.5, tune=0, decay=.5, pitch=0, ms=12, c=.5):
        self.p.stdin.write(f'{i} {a} {b} {tune} {decay} {pitch} {ms} {c}\n'.encode())
        self.p.stdin.flush()
        n, = struct.unpack('<i', self.p.stdout.read(4))
        if n < 1:
            raise ValueError(f'{i}: not silent after 10 seconds')
        x = np.frombuffer(self.p.stdout.read(4*n), dtype='<f4')
        if x.size != n or not np.isfinite(x).all() or np.abs(x).max() >= 1:
            raise ValueError(f'{i}: invalid peak {np.abs(x).max()} at {a,b,c,tune,decay}')
        return x


def features(x):
    # Energy duration, centroid, spectral flatness, early/late pitch ratio,
    # and the fraction of the energy in the first 10 ms. Log units.
    e = np.cumsum(x.astype(float)**2)
    if e[-1] < 1e-6:
        raise ValueError('inaudible')
    end = np.searchsorted(e, e[-1]*.97)
    y = np.pad(x[:32768], (0, max(0, 32768-len(x))))
    spec = abs(np.fft.rfft(y.reshape(-1, 2048)*np.hanning(2048))).sum(axis=0)+1e-10
    centroid = np.average(np.arange(len(spec)), weights=spec)
    noise = np.exp(np.log(spec).mean())/spec.mean()
    def pitch(w):
        return 1+abs(np.fft.rfft(w*np.hanning(len(w)), 8192)).argmax()
    drop = pitch(y[:1024])/pitch(y[1024:3072])
    return np.log([end+1, centroid+1, noise+.001, drop, e[min(441,len(x)-1)]/e[-1]+.001])


def onset(x, size):
    # Long tails hide changes to the click (~6 ms) and body (~23 ms).
    # Use octave bands relative to onset power, with a -60 dB floor.
    y = np.pad(x[:size], (0, max(0, size-len(x))))
    power = abs(np.fft.rfft(y*np.hanning(size)))**2
    bands = np.add.reduceat(power, [0, *2**np.arange(1, int(np.log2(size))-1)])
    return .5*np.log(bands/max(power.sum(), 1e-12) + 1e-6)


def distinct(name, sweeps, attacks=None):
    directions = []
    listen = []
    for axis, (label, sweep) in enumerate(zip('ABC', sweeps)):
        for i,j in ((0,1),(1,2),(2,3),(3,4),(0,4),(0,2),(2,4)):
            distance=np.linalg.norm(sweep[j]-sweep[i])
            if np.isfinite(distance) and distance >= .035:
                continue
            span = f'{name}: knob {label} {i*25}-{j*25}% ({distance:.4f})'
            # Keep all existing checks. A weak quarter step needs separate
            # evidence in the transient and remains on the listening list.
            if j == i+1 and attacks is not None and np.isfinite(distance):
                change = max(np.linalg.norm(w[j] - w[i]) for w in attacks[axis])
                if np.isfinite(change) and change >= .035:
                    listen.append(f'{span}, onset {change:.4f}')
                    continue
            raise ValueError(f'{span} has a dead span')
        directions.append(sweep[-1]-sweep[0])
    for i,j in itertools.combinations(range(len(directions)),2):
        a,b = directions[i],directions[j]
        if np.argmax(abs(a)) == np.argmax(abs(b)):
            residual = b-a*np.dot(a,b)/np.dot(a,a)
            if np.linalg.norm(residual)<.045:
                raise ValueError(f'{name}: knobs {"ABC"[i]} and {"ABC"[j]} track the same feature')
    return listen


def fingerprint(x):
    # Time-resolved spectrum, normalized to reject pure gain differences.
    y = np.zeros(16384)
    y[:len(x[:16384])] = x[:16384]
    spectrum = np.abs(np.fft.rfft(y.reshape(-1,512)*np.hanning(512)))
    norm = np.linalg.norm(spectrum)
    if not np.isfinite(norm) or norm < 1e-6:
        raise ValueError('empty attack')
    return (spectrum/norm).ravel()


def independent(hits):
    # A combination of the first two movements can pass pairwise checks.
    # Require energy outside their plane, including when A and B are not
    # independent in this representation.
    a,b,c = [fingerprint(axis[-1])-fingerprint(axis[0]) for axis in hits]
    ab = np.column_stack((a,b))
    extra = c-ab@np.linalg.lstsq(ab,c,rcond=None)[0]
    if np.linalg.norm(extra)<.045:
        raise ValueError('C repeats a combination of A and B')


def check_combinations(renderer,i):
    positions = [(0,0),(0,1),(1,0),(1,1),(.25,.75),(.75,.25)]
    for a,b in positions:
        lo,mid,hi = [fingerprint(renderer.hit(i,a,b,c=c)) for c in (0,.5,1)]
        if (np.linalg.norm(hi-lo)<.035 or
                min(np.linalg.norm(mid-lo),np.linalg.norm(hi-mid))<.01):
            raise ValueError(f'C disappears at A={a}, B={b}')


def test(morph=False):
    data = rows()
    errors = []
    defaults = []
    with Renderer(morph) as r:
        for i,(name,kind,axis_a,axis_b,_,axis_c) in enumerate(data):
            try:
                assert TYPES[int(kind)] and len({axis_a,axis_b,axis_c})==3
                hits = [[r.hit(i, **{key:v}) for v in np.linspace(0,1,5)] for key in ('a','b','c')]
                sweeps = np.array([[features(x) for x in axis] for axis in hits])
                attacks = [[np.array([onset(x, n) for x in axis]) for n in (256,1024)]
                           for axis in hits]
                for span in distinct(name, sweeps, attacks):
                    print('Listen:', span)
                independent(hits)
                check_combinations(r,i)
                for a,b,tune,decay,c in itertools.product((0,1),(0,1),(-1,1),(0,1),(0,.5,1)):
                    r.hit(i,a,b,tune,decay,c=c)
                for tune,ms in itertools.product((-1,1),(1,100)):
                    r.hit(i, tune=tune, pitch=48, ms=ms)
                f = sweeps[0][2]
                for other,x in defaults:
                    if np.linalg.norm(x-f)<.06:
                        raise ValueError(f'{name} too close to {other}')
                defaults.append((name,f))
            except (ValueError, AssertionError) as e:
                errors.append(f'{name}: {e}')
    # A gain-only copy must not pass the independence check.
    try:
        independent([hits[0],hits[1],[2*x for x in hits[0]]])
    except ValueError as e:
        assert 'repeats' in str(e)
    else:
        raise AssertionError('gain-only copy of A passed as C')
    # A plateau only at a quarter step must fail even if endpoints differ.
    curve = np.arange(25).reshape(5,5)
    other = np.zeros_like(curve)
    other[:,0] = np.arange(5)
    controls = [(curve*0, 'dead span'), (curve, 'same feature')]
    for i in range(4):
        plateau = other.copy()
        plateau[i+1] = plateau[i]
        controls.append((plateau, f'{25*i}-{25*(i+1)}%'))
    for control, expected in controls:
        try:
            distinct('control', (curve,control), ([curve],[control]))
        except ValueError as e:
            if expected not in str(e):
                raise
            print('Caught',e)
        else:
            raise AssertionError('broken knob passed: '+expected)
    mode = 'Morph' if morph else 'Classic'
    print(f'{mode}: {len(defaults)}/{len(data)} catalogue rows pass')
    if errors:
        raise SystemExit('\n'.join(errors))
    assert len(set(row[0] for row in data))==len(data)==142
    # A saved Sound number selects a specific row, not just a family.
    published = ''.join('\t'.join(row)+'\n' for row in data[:142])
    assert hashlib.sha256(published.encode()).hexdigest() == (
        '512439d883c6708c5f6d31d38e344f8c86b6a971679b9207f84f85558d42505e'
    ), '0.10 sound IDs, models or control labels changed'
    original = ''.join('\t'.join(row[:5])+'\n' for row in data[:100])
    assert hashlib.sha256(original.encode()).hexdigest() == (
        '8298baa1096c5fc2e8abe970d2f52004c4186e4a63f2bfed8f41d7a035f2f807'
    ), '0.4 sound names, axes, model IDs or order changed'
    assert {int(row[1]) for row in data[100:]} == set(range(len(TYPES)))
    assert {row[4] for row in data[100:]} == {f'3:{i}' for i in range(6)}
    for i,kind in enumerate(TYPES):
        assert sum(int(row[1])==i for row in data)>=3, kind


if __name__ == '__main__':
    test()
    test(morph=True)
