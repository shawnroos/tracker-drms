"""Measure rendered recipes, not their parameter ranges."""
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
    def __enter__(self):
        self.p = subprocess.Popen([EXE, 'render'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        return self

    def __exit__(self, *_):
        self.p.stdin.close()
        if self.p.wait():
            raise RuntimeError('renderer failed')

    def hit(self, i, a=.5, b=.5, tune=0, decay=.5):
        self.p.stdin.write(f'{i} {a} {b} {tune} {decay}\n'.encode())
        self.p.stdin.flush()
        n, = struct.unpack('<i', self.p.stdout.read(4))
        if n < 1:
            raise ValueError(f'{i}: not silent after 10 seconds')
        x = np.frombuffer(self.p.stdout.read(4*n), dtype='<f4')
        if x.size != n or not np.isfinite(x).all() or np.abs(x).max() >= 1:
            raise ValueError(f'{i}: invalid peak {np.abs(x).max()} at {a,b,tune,decay}')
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


def distinct(name, sweeps):
    directions = []
    for label, sweep in zip('AB', sweeps):
        if min(np.linalg.norm(sweep[j]-sweep[i]) for i,j in ((0,4),(0,2),(2,4))) < .035:
            raise ValueError(f'{name}: knob {label} has a dead span')
        directions.append(sweep[-1]-sweep[0])
    a,b = directions
    if np.argmax(abs(a)) == np.argmax(abs(b)):
        residual = b-a*np.dot(a,b)/np.dot(a,a)
        if np.linalg.norm(residual)<.045:
            raise ValueError(f'{name}: knobs A and B track the same feature')


def test():
    data = rows()
    errors = []
    defaults = []
    with Renderer() as r:
        for i,(name,kind,axis_a,axis_b,_) in enumerate(data):
            try:
                assert TYPES[int(kind)] and axis_a!=axis_b
                sweeps = [np.array([features(r.hit(i, **{key:v})) for v in np.linspace(0,1,5)])
                          for key in ('a','b')]
                distinct(name, sweeps)
                for args in itertools.product((0,1),(0,1),(-1,1),(0,1)):
                    r.hit(i,*args)
                f = sweeps[0][2]
                for other,x in defaults:
                    if np.linalg.norm(x-f)<.06:
                        raise ValueError(f'{name} too close to {other}')
                defaults.append((name,f))
            except (ValueError, AssertionError) as e:
                errors.append(f'{name}: {e}')
    # Both negative controls must trip the same function as production data.
    curve = np.arange(25).reshape(5,5)
    for control in (curve*0,curve):
        try:
            distinct('control', (curve,control))
        except ValueError as e:
            print('Caught',e)
        else:
            raise AssertionError('broken knob passed')
    print(f'{len(defaults)}/{len(data)} catalogue rows pass')
    if errors:
        raise SystemExit('\n'.join(errors))
    assert len(set(row[0] for row in data))==len(data)==100
    for i,kind in enumerate(TYPES):
        assert sum(int(row[1])==i for row in data)>=3, kind


if __name__ == '__main__':
    test()
