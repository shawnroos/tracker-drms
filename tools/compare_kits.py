"""Generate one self-contained stereo A/B page per edited groove, usable from file://."""
import base64
from html import escape
from pathlib import Path
import wave

import numpy as np
from make_patches import BUILD, KITS, PREVIEWS, SHOWCASE
from kits import steps


def page_name(name):
    return 'index.html' if name=='Hand to Hand' else f'{PREVIEWS.index(name)}.html'


def build(folder, data):
    folder.mkdir(parents=True,exist_ok=True)
    template=Path(__file__).with_suffix('.html').read_text()
    labels={row[0]:row[5] for row in data}
    order=PREVIEWS[38:]+PREVIEWS[1:38]
    for i,name in enumerate(order):
        family,description,bpm,_=SHOWCASE[name]
        deck,mix=KITS[name]
        options=''.join(f'<option value="{page_name(n)}"{" selected" if n==name else ""}>{escape(n)}</option>'
                        for n in order)
        rows=[]
        for j,sound in enumerate(deck,1):
            value=mix.get(f'{j} Knob C')
            if value is not None:
                percent=round((value-.5)*100)
                rows.append(f'<tr><td>{j}</td><td>{escape(sound)}</td><td>{labels[sound]}</td>'
                            f'<td>{percent}%</td></tr>')
        # Both sides are the decoded ARM mix before any listening gain.
        # Attenuate only the louder side. Keep timing, panning and FX intact.
        clips=[]
        levels=[]
        for source in (BUILD/'neutral',BUILD):
            path=source/(name+'.wav')
            with wave.open(str(path),'rb') as f:
                assert (f.getnchannels(),f.getframerate(),f.getsampwidth())==(2,44100,2)
                x=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(float)
            assert np.max(abs(x))<32767 and np.linalg.norm(x)>0
            levels.append(np.linalg.norm(x))
            clips.append(base64.b64encode(path.read_bytes()).decode('ascii'))
        gains=[float(min(levels)/v) for v in levels]
        page=template
        for key,value in dict(name=escape(name),family=escape(family),description=escape(description),
                              bpm=bpm,options=options,rows=''.join(rows),steps=len(steps(name)),
                              next=page_name(order[(i+1)%len(order)]),gains=gains,group=3 if len(steps(name))==12 else 4,
                              neutral=clips[0],edited=clips[1]).items():
            page=page.replace('{{'+key+'}}',str(value))
        assert '{{' not in page
        (folder/page_name(name)).write_text(page)
    print(f'{len(order)} stereo kit comparisons:',folder/'index.html')
