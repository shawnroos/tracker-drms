"""Build an offline, equal-energy listening comparison alongside the dry gallery."""
import json
from pathlib import Path
import wave

import numpy as np
from catalogue import Renderer, rows

TARGET_NORM = 3.2  # Equal energy, with headroom for the shortest snap.
EXAMPLES = {
    'Clap': 'Count the hands before the tail. Spread stays fixed.',
    'Dub Chord': 'Listen for high notes first, a single chord, then the bass note first.',
    'Analog Kick': 'Listen just after the click. Headphones help with the low end.',
    'Analog Snare': 'Follow the wire buzz after the shell rings.',
    'Closed Hat': 'Listen for the balance between the stick and the metallic wash.',
    'Cowbell': 'Compare the first knock with the ringing metal behind it.',
    'Floor Tom': 'Listen for a hollow overtone in the first few cycles.',
    'Wood Block': 'Compare the soft and hard strikes on the same block.',
    'Temple Bell': 'Listen for overtones breaking up around the bell note.',
    'Yah': 'Listen for a change in the way the vowel starts.',
    'Felt Kick': 'Listen to the resonances above the bass note.',
    'Tea Towel': 'Follow the ring of the head underneath the wires.',
    'Seed Pod': 'Listen for space between seeds, then a continuous cascade.',
    'Bell & Bow': 'Compare the pitches in the wash behind the first ping.',
    'Finger Snap': 'Listen to the noise and the short knock beneath it.',
    'Palm Bass': 'Follow the upper harmonics. The bass note stays put.',
}


def build(folder):
    folder.mkdir(parents=True,exist_ok=True)
    data = rows()
    by_name = {r[0]:i for i,r in enumerate(data)}
    cases = [by_name[name] for name in EXAMPLES]
    assert {data[i][5] for i in cases} == {r[5] for r in data}
    sounds = [[data[i][0],*data[i][2:4],data[i][5],EXAMPLES[data[i][0]]] for i in cases]
    for mode in range(2):
        with Renderer(bool(mode)) as r:
            for preset,(a,b) in enumerate(((.5,.5),(.25,.75))):
                for index,i in enumerate(cases):
                    for step in range(5):
                        x = r.hit(i,a,b,c=step/4)[:44100].astype(float)
                        n = min(512,len(x))
                        x[-n:] *= np.linspace(1,0,n)
                        x = np.pad(x,(0,44100-len(x)))
                        x *= TARGET_NORM / np.linalg.norm(x)
                        assert np.max(np.abs(x)) < .99, (i,mode,preset,step)
                        pcm = np.round(x*32767).astype('<i2')
                        path = folder/f'{index}-{mode}-{preset}-{step}.wav'
                        with wave.open(str(path),'wb') as f:
                            f.setparams((1,2,44100,0,'NONE',''))
                            f.writeframes(pcm.tobytes())
                        with wave.open(str(path),'rb') as f:
                            samples = np.frombuffer(f.readframes(44100),dtype='<i2')
                            assert len(samples)==44100 and abs(np.linalg.norm(samples/32767)-TARGET_NORM)<.001
    template = Path(__file__).with_name('compare_character.html').read_text()
    (folder/'index.html').write_text(template.replace('/*sounds*/',json.dumps(sounds)))
    print(f'{len(cases)*20} level-matched hits verified:',folder/'index.html')


if __name__=='__main__':
    build(Path(__file__).resolve().parents[1]/'build/audition/compare')
