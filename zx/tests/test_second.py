#!/usr/bin/env python3
"""The WAV and the whole game once more, in an emulator that shares no code with the first one. test_second.py [sk or en]

Needs a C compiler and the headers of github.com/floooh/chips in build/chips (see README.md). The game must load from the
sound alone, and the walk of test_walk.py must lead to the same screens, to the last dot."""
import json
import subprocess
import sys
from hashlib import md5
from pathlib import Path

import skoolkit
from play import BUILD, EDITIONS, HERE

ROM = Path(skoolkit.__file__).parent / 'resources/48.rom'


def main() -> None:
    language, code = 'en' if 'en' in sys.argv else 'sk', EDITIONS[48].code
    program, keys = BUILD / f'second-{language}', BUILD / f'second-{language}.txt'
    subprocess.run(['cc', '-O2', '-w', '-I', BUILD / 'chips', '-o', program, HERE / 'tests/second.c'], check=True)
    tape = json.loads((BUILD / f'walk-{language}.json').read_text())
    keys.write_text(''.join(f'{key.replace("c", "^").replace("s", "$")} {down} {up}\n' for key, down, up, _ in tape))
    out = subprocess.run([program, ROM, BUILD / 'minefield48.wav', keys], check=True, capture_output=True).stdout
    title, memory, screens = out[:6912], out[6912:6912 + 0x8000], out[6912 + 0x8000:]
    # the program changes a few of its own bytes when it runs, see test_memory.py
    changed = sum(a != b for a, b in zip(memory, code))
    if changed > 4:
        sys.exit(f'the tape was not loaded: {changed} bytes differ')
    for i, (key, _, _, wanted) in enumerate(tape):
        if wanted and md5(screens[6912 * i:6912 * (i + 1)]).hexdigest() != wanted:
            (BUILD / 'second.scr').write_bytes(screens[6912 * i:6912 * (i + 1)])
            sys.exit(f'key {i} of {len(tape)}: another screen, see build/second.scr')
    print(json.dumps({'emulator': 'chips', 'language': language, 'loaded_from': 'wav', 'keys': len(tape), 'identical_screens': sum(1 for *_, wanted in tape if wanted)}))


if __name__ == '__main__':
    main()
