"""Verify the exact bytes before atomically publishing a local zip."""
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from make_patches import BUILD, ROOT, KITS
from test_release import NAME, SYNTH, PATCHES, test


def main():
    dist=ROOT/'dist'
    dist.mkdir(exist_ok=True)
    files={SYNTH:BUILD/'DRMS.psyn','INSTALL.md':ROOT/'INSTALL.md','LICENSE':ROOT/'LICENSE'}
    for kit in KITS:
        for folder in ('', 'Previews/'):
            relative = folder+kit+'.patch'
            files[PATCHES+relative]=BUILD/'patches'/relative
    with TemporaryDirectory(dir=dist) as tmp:
        candidate=Path(tmp)/NAME
        with ZipFile(candidate,'w') as z:
            for name,source in sorted(files.items()):
                z.writestr(ZipInfo(name),source.read_bytes(),compress_type=ZIP_DEFLATED)
        test(candidate)
        target=candidate.replace(dist/NAME)
        print(hashlib.sha256(target.read_bytes()).hexdigest(),target)


if __name__=='__main__':
    main()
