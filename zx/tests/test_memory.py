#!/usr/bin/env python3
"""A real Spectrum wakes up with rubbish in its memory, and the game may use only what is its own. test_memory.py [48 or 128]

The same keys with three different contents of the RAM must give the same screens, the program must not change where it is not meant to,
the stack must have room, and nobody writes between the things that the game keeps above its code."""
import json
import random
import sys
from hashlib import md5

from play import BUILD, Machine

START, STACK = 0x8000, 0xFD00
kind = sys.argv[1] if len(sys.argv) > 1 else '48'
keys = json.loads((BUILD / 'walk-en.json').read_text())
results, depth, names = [], 0, []
for seed in range(3):
    m, dice = Machine(kind), random.Random(seed)
    code = m.edition.code
    if seed:                                                # the tape has filled the screen and the program, the rest is left
        for place in (*range(0x5B00, START), *range(START + len(code), 0x10000)):
            if not m.sim.registers[12] - 64 <= place < m.sim.registers[12] + 64:
                m.memory[place] = dice.randrange(256)
    m.until('title.key', 5000)
    m.frames(20)
    free = m.sym['SONG'] + 0x100                            # what is made up on the spot takes less
    for place in range(free, m.sim.registers[12] - 32):
        m.memory[place] = 0xA5
    shots = []
    for key, down, up, wanted in keys:
        m.tap(key, down, up)
        if wanted:
            shots.append(md5(m.screen()).hexdigest())
    results.append(shots)
    used = next(p for p in range(free, STACK) if m.memory[p] != 0xA5)
    depth = max(depth, STACK - used)
    changed = [place for place, byte in enumerate(code, START) if m.memory[place] != byte]
    names = sorted({m.near(place).split('+')[0] for place in changed})
assert results.count(results[0]) == 3, f'the game depends on what was in the memory before: {[i for i, s in enumerate(zip(*results)) if len({*s}) > 1]} of {len(results[0])}'
variables = {'date', 'strip', 'land', 'below.n', 'solvable.back', 'glyph.attr', 'tone.edge1', 'tone.edge2', 'tone.end', 'buzz.edge'}
assert {*names} <= variables, names
print(json.dumps({'machine': kind, 'screens': len(results[0]), 'machines': 3, 'stack_used': depth, 'stack_free': STACK - free - depth, 'changes_itself_at': names}))
assert STACK - free - depth > 256
