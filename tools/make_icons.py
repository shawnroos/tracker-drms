"""Render and verify the monochrome DRMS masters with librsvg."""
import io
import subprocess
from pathlib import Path
from PIL import Image
from catalogue import rows, TYPES

ROOT = Path(__file__).resolve().parents[1] / 'assets/icons'


def main():
    png = ROOT/'png'
    png.mkdir(parents=True,exist_ok=True)
    assert {int(row[1]) for row in rows()} == set(range(len(TYPES)))
    html = ['<!doctype html><title>DRMS / Icons</title><style>body{background:#e9e6df;font:16px monospace;display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr))}figure{margin:16px}img{margin:6px}</style>']
    for size in (32,64):
        seen = set()
        for kind in TYPES:
            source = ROOT / f'{kind}.svg'
            data = subprocess.check_output(['rsvg-convert','-w',str(size),str(source)])
            layer = Image.open(io.BytesIO(data)).convert('RGBA')
            image = layer.getchannel('A').point(lambda alpha: 255 if alpha<128 else 0, '1')
            assert image.size==(size,size) and image.getextrema()==(0,255),kind
            assert image.tobytes() not in seen,kind
            seen.add(image.tobytes())
            target = png/f'{kind}-{size}.png'
            # Retain byte-identical tracked exports across zlib versions.
            if target.exists():
                with Image.open(target) as prior:
                    if prior.mode=='1' and prior.size==image.size and prior.tobytes()==image.tobytes():
                        continue
            image.save(target)
    for kind in TYPES:
        html.append(f'<figure><img alt="" src="png/{kind}-32.png"><img alt="" src="png/{kind}-64.png"><figcaption>{kind}</figcaption></figure>')
    (ROOT/'index.html').write_text('\n'.join(html))
    print(len(TYPES),'distinct icons at both 32 and 64 pixels')


if __name__=='__main__':
    main()
