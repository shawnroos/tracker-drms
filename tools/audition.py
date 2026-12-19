"""Offline listening desk: dry hits, pitch comparisons, sweeps and factory kit demos."""
import shutil
import wave
from html import escape
from pathlib import Path

import numpy as np
from catalogue import Renderer, TYPES, features, rows
from compare_character import build as build_comparison
from compare_kits import build as build_kits, page_name
from make_patches import BUILD, KITS, ROOT, SHOWCASE
from pitch import DROPS, kit_drop

OUT=BUILD/'audition'


def save(path, hits):
    # Preserve relative loudness across all five settings. Fade each tail
    # just before the next attack so the sweep doesn't hide a quiet hit.
    step=33075
    frames=[]
    for hit in hits:
        x=hit[:step].copy() if len(hits)>1 else hit.copy()
        n=min(512,len(x))
        x[-n:]*=np.linspace(1,0,n)
        frames.append(np.pad(x,(0,max(0,step-len(x)))))
    with wave.open(str(path),'wb') as wav:
        wav.setparams((1,2,44100,0,'NONE',''))
        wav.writeframes((np.concatenate(frames)*32767).astype('<i2').tobytes())


def slot_label(kit, number, sound):
    drop = kit_drop(kit,sound)
    label = f'{number} {sound}'
    return label if not drop else f'{label} (+{drop[0]:g} st, {drop[1]} ms)'


def verify(folder):
    page=(folder/'index.html').read_text()
    assert page.count('<article ')==142+len(KITS)
    assert len(KITS)==46
    expected=[f'{i}-{tag}.wav' for i in range(142) for tag in ('hit','a','b','c','decay','tune','drop')]
    for file in expected+[name+'.wav' for name in KITS]:
        assert f'data-wav="{file}"' in page, file
        with wave.open(str(folder/file),'rb') as wav:
            x=np.frombuffer(wav.readframes(wav.getnframes()),dtype='<i2').astype(int)
            assert 32<abs(x).max()<32767, file
    for kind in TYPES:
        assert (folder/(kind+'.svg')).is_file() and f'src="{kind}.svg"' in page


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    data=rows()
    demos=[]
    models=['Membrane','Particles','Metal','Contact','String','Chord']
    previous=None
    for name,(deck,_) in KITS.items():
        family,description,bpm,_=SHOWCASE[name]
        if family!=previous:
            if previous:
                demos.append('</section>')
            demos.append(f'<section><h2>{escape(family)}</h2>')
            previous=family
        shutil.copyfile(BUILD/(name+'.wav'),OUT/(name+'.wav'))
        slots=' · '.join(slot_label(name,i,sound) for i,sound in enumerate(deck or [r[0] for r in data[:9]],1))
        new_kit=family=='Hybrids'
        compare=(f'<a href="kits/{page_name(name)}" aria-label="Compare {name}">A/B</a>'
                 if name!='808' else '')
        demos.append(f'<article class="kit" data-new="{int(new_kit)}" data-name="Kit: {name}">'
                     f'<button class="hit" data-wav="{name}.wav">{name}</button>'
                     f'<span>{bpm} BPM</span>{compare}<details><summary>{escape(description)}</summary>'
                     f'<p>{escape(slots)}</p></details>'
                     f'<button class="pick" aria-pressed="false" aria-label="Shortlist {name} kit">☆</button></article>')
    demos.append('</section>')
    sections=[]
    assert len(data)==142
    with Renderer() as r:
        for kind_id,kind in enumerate(TYPES):
            shutil.copyfile(ROOT/'assets/icons'/(kind+'.svg'),OUT/(kind+'.svg'))
            sections.append(f'<section><h2><img src="{kind}.svg" alt="">{kind.replace("-"," ")}</h2>')
            for i,(name,k,a,b,model,c) in enumerate(data):
                if int(k)!=kind_id:
                    continue
                family=models[int(model[2:])] if model.startswith('3:') else ''
                source=f'{family} · ' if family else ''
                title=escape(name)
                x=r.hit(i)
                length,centroid=np.exp(features(x)[:2])
                save(OUT/f'{i}-hit.wav',[x])
                controls=[]
                for key,label in [('a',a),('b',b),('c',c),('decay','Decay'),('tune','Tune')]:
                    hits=[r.hit(i,**{key:v}) for v in np.linspace(-1 if key=='tune' else 0,1,5)]
                    save(OUT/f'{i}-{key}.wav',hits)
                    controls.append(f'<button data-wav="{i}-{key}.wav" aria-label="{title}: sweep {label}">{label}</button>')
                depth,ms=DROPS[name]
                bent=r.hit(i,pitch=depth,ms=ms)
                save(OUT/f'{i}-drop.wav',[x,bent,x,bent])
                label=f'{title}: Drop off, then +{depth:g} st / {ms} ms'
                controls.append(f'<button data-wav="{i}-drop.wav" aria-label="{label}" title="{label}">Drop</button>')
                sections.append(f'<article data-id="{i}" data-new="{int(bool(family))}" data-name="{title}"><button class="hit" data-wav="{i}-hit.wav"><small>{i+1:02}</small> {title}</button>'
                                f'<span>{source}{length/44.1:.0f} ms · {(centroid-1)*44.1/2048:.1f} kHz</span>'
                                f'<div>{"".join(controls)}</div><button class="pick" aria-pressed="false" aria-label="Shortlist {title}">☆</button></article>')
            sections.append('</section>')
    template=Path(__file__).with_name('audition.html').read_text()
    (OUT/'index.html').write_text(template.replace('<!--kits-->',''.join(demos)).replace('<!--list-->',''.join(sections)))
    build_comparison(OUT/'compare')
    build_kits(OUT/'kits',data)
    verify(OUT)
    print(7*len(data)+len(KITS),'audio clips verified:',OUT/'index.html')


if __name__=='__main__':
    main()
