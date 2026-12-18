"""Compile the gallery's rhythms into fixed-size ROM data, not audio files."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'patches'))
from kits import KITS, PREVIEWS, SHOWCASE, steps


def generate():
    if set(PREVIEWS) != set(KITS) or len(PREVIEWS) != len(KITS):
        raise ValueError('each kit needs one permanent preview ID')
    print('#pragma once\n#include <cstdint>\nnamespace drms {')
    print('struct PreviewStep { uint16_t block; uint8_t notes[4]; };')
    print('struct Groove { const char* name; int count; PreviewStep steps[16]; };')
    print('inline constexpr Groove grooves[] = {')
    for name in PREVIEWS:
        bpm = SHOWCASE[name][2]
        cells = steps(name)
        melody = iter((48,53,55,59,55,53,48,50,52,55,57,59,57,55,52,50))
        keys = (60,62,64,65,67,69,71,72)
        print('  {', json.dumps(name), ',', len(cells), ', {')
        for i, cell in enumerate(cells):
            notes = [next(melody) if slot==9 else keys[slot-1] for slot in cell]
            block = round(i*44100*15/(128*bpm))
            print('    {', block, ', {', ','.join(map(str, notes)), '} },')
        print('  } },')
    print('};\n} // namespace drms')


if __name__ == '__main__':
    generate()
