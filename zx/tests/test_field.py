#!/usr/bin/env python3
"""The same date makes the same field as on the web: every cell, both gaps, the ground, the number of mines, the first plane.

    test_field.py [first date] [days] [days between them]"""
import json
import subprocess
import sys

from play import HERE, MAP, VARS, Machine

first, days, step = (sys.argv[1:] + ['2026-12-25', '12', '1'][len(sys.argv) - 1:])[:3]
web = subprocess.run(['node', HERE / 'tests/fields.mjs', str(HERE / 'build/web.mjs'), first, days, step], capture_output=True, text=True, check=True).stdout.splitlines()
KINDS = {0x11: 'roof', 0x12: 'roof', 0x13: 'roof', 0x14: 'eave', 0x15: 'brick', 0x16: 'side', 0x17: 'window', 0x30: 'concrete', 0x31: 'chimney'}
m = Machine(bare=True)
m.call('setupint')
longest, tries, pictures = 0, 0, {}
for line in web:
    want = json.loads(line)
    m.poke('date', *(int(c) for c in want['date'] if c != '-'))
    m.poke('daily', 1)
    m.poke('level', want['level'])
    before = m.sim.registers[25]
    m.call('sow')
    longest = max(longest, (m.sim.registers[25] - before) / 3500)
    tries = max(tries, m.v('attempt'))
    got = m.field()
    name = f"{want['date']} level {want['level'] + 1}"
    for i, (g, w) in enumerate(zip(got, want['cells'])):
        if w == 'b':
            assert g in KINDS, f'{name}: cell {i} is {g:#x}, not a building'
            assert pictures.setdefault(want['look'][i], g) == g, f'{name}: cell {i} looks different'
        else:
            assert g == w, f'{name}: cell {i % 32},{i // 32} is {g:#x}, not {w:#x}'
    ours = dict(start=m.v('start'), exit=m.v('exit'), terrain=m.v('terrain'), mines=m.word('mines'), lives=m.v('lives'))
    assert ours == {k: want[k] for k in ours}, (name, ours)
    assert abs(m.word('wait') * 20 - want['first']) <= 20, (name, m.word('wait') * 20, want['first'])
assert len(set(pictures.values())) == len(pictures) == 9, pictures
print(f'{len(web)} fields are those of the web, at most {tries + 1} tries and {longest / 1000:.1f} s')
