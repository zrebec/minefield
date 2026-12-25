#!/usr/bin/env python3
"""The keyboard of a level against that of the web game: the last key wins, held it repeats after 1.2 s and then with every step,
SYMBOL SHIFT makes a flag of a direction. test_keys.py [seed]

Every frame `scan` reads the ports as the interrupt does and `step` would see what `command` and `heading` make of it. Then every key
alone, on all of its places, and what happens to the keys when more is pressed than anybody can."""
import json
import subprocess
import sys

from play import BUILD, HERE, Machine

seed = sys.argv[1] if len(sys.argv) > 1 else '1'
frames = [json.loads(line) for line in subprocess.run(['node', HERE / 'tests/keys.mjs', str(BUILD / 'web.mjs'), seed, '12000'], capture_output=True, text=True, check=True).stdout.splitlines()]
m = Machine(bare=True)


def fresh():
    m.memory[0xF000:0xF600] = [0] * 0x600
    m.call('setupint')
    m.poke('playing', 255)


def read(keys):
    m.ports.key = keys
    m.call('scan')
    m.call('command')
    heading = m.call('heading')[0]
    out = [heading, m.v('pflag'), m.v('pdflag'), m.v('ppause')]
    m.poke('pflag', 0, 0, 0)
    return out


for places in ('QPAOFHs', '7865FHs'):                       # letters, and the arrows of the Spectrum
    fresh()
    for i, (down, *wanted) in enumerate(frames):
        later = frames[i + 1][0] if i + 1 < len(frames) else down      # `scan` wants to see a key up twice, so here it goes up one frame sooner
        got = read(''.join(places[k] for k in down if k in later))
        assert got == wanted, f'{places}, frame {i}: {[places[k] for k in down]} gives {got}, not {wanted}; before that {frames[max(i - 3, 0):i]}'

fresh()
names = 'pimm repdir repkey reptime pflag pdflag ppause psonar pquit'.split()
for key in 'cZXCVASDFGQWERT1234509876POIUYeLKJH_sMNB':
    fresh()
    m.poke('daily', 1)
    m.poke('runs', 2)                                       # so that D, E and G stay silent
    m.ports.key = key
    m.call('scan')
    m.call('command')
    got = {n for n in names if m.v(n)} | ({'music'} if m.v('quiet') else set())
    wanted = {'pimm', 'repdir', 'repkey', 'reptime'} if key in 'QAOP5678' else {'F': {'pflag'}, 'H': {'ppause'}, 'D': {'psonar'}, 'X': {'pquit'}, 'M': {'music'}}.get(key, set())
    assert got - {'repkey'} == wanted - {'repkey'}, (key, got)
fresh()
m.ports.key = 'ASDFGQWERTPOIUYLKJH'                         # nineteen at once: only eight are kept, and nothing else is written over
before = m.memory[0xF000:0xF600]
m.call('scan')
assert m.v('kcount') == 8
kept = {m.sym['kcount'] + i for i in range(9)} | {m.sym['ROWS'] + i for i in range(16)}
changed = {0xF000 + i for i, (a, b) in enumerate(zip(before, m.memory[0xF000:0xF600])) if a != b}
assert changed <= kept, [hex(a) for a in changed - kept]
print(f'{2 * len(frames)} frames of the keyboard are read as on the web, {sum(1 for f in frames if f[1])} steps, {sum(1 for f in frames if f[3])} flags with SYMBOL SHIFT')
