#!/usr/bin/env python3
"""The rules frame by frame: somebody plays the web game and the Spectrum has to be in the same state after every fiftieth of a second.

    test_rules.py <file of trace.mjs> <date> <level> [{"red": 1, ..., "left": ms}]"""
import json
import sys

from play import MAP, Machine

path, date, level = sys.argv[1:4]
lines = [json.loads(line) for line in open(path)]
m = Machine(bare=True)
s = m.sym
m.memory[0xF000:0xF600] = [0] * 0x600                   # as `begin` does
m.poke('lang', s['texts1'] & 255, s['texts1'] >> 8)
m.call('setupint')
m.poke('speaker', 0)
m.poke('date', *(int(c) for c in date if c != '-'))
m.poke('daily', 1)
m.poke('level', int(level))
m.call('sow')
m.poke('told', 9)
m.poke('playing', 255)
m.sim.registers[24] = s['enter']                        # what a level shows and sets up before its first frame
assert m.go(s['main'], 5000, False)
if len(sys.argv) > 4:                                   # what he brings along, and how much time there is, as for trace.mjs
    start = json.loads(sys.argv[4])
    m.poke('bag', *(start.get(k, 0) for k in ('red', 'cyan', 'gold', 'green')))
    left = start.get('left', 600_000) // 20
    m.poke('tsec', left // 50 & 255, left // 50 >> 8)
    m.poke('tsub', left % 50)
SOLID, seen, want = 16, 0, [0] * 576


def bcd(*values):
    return int(''.join(f'{v:02x}' for v in values))


def plane(name):
    at = s[name]
    b = m.memory[at:at + 8]
    if not b[0]:
        return 0
    x = b[1] + 256 * b[2]
    x -= 65536 * (x > 32767)
    row = b[5] + 256 * b[6] - MAP >> 5
    return [x * 25 + b[3] if b[4] else x * 25 - b[3] + 24, b[4], row]


def state():
    v, w = m.v, m.word
    return dict(phase=v('phase'), runs=v('runs'), at=w('cellp') - MAP, face=v('face'), walks=int(v('walk') > 0), buffer=v('buffer'), lives=v('lives'),
                score=bcd(*(v('score', i) for i in range(3))), bag=[v('bag', i) for i in range(4)], left=w('tsec') * 50 + v('tsub'), mines=w('mines'), combo=w('combo'),
                night=v('night'), cycle=v('cycle'), enemy=plane('enemy'), friend=plane('friend'), near=v('near4'), far=v('far4'),
                dropped=v('ndrop') if v('dropt') else 0,
                stats=[w('esec') * 50 + v('esub'), w('steps'), w('backs'), w('flagged'), w('onmines'), w('deaths'), w('picked'), w('bestc')])


for number, line in enumerate(lines):
    w = line.pop('w')
    cells = line.pop('cells')
    for k, value in cells:
        want[k] = value
    held = [w.get('dir', 0), 0, 0, 0, w.get('flag', 0), w.get('dirflag', 0), w.get('pause', 0) if m.v('runs') else 0, 0, 0]
    m.poke('pimm', *held)
    m.poke('said', 0)
    m.call('step', 500)
    while m.v('fallen') == 2:                           # the web drops all in one frame, here it is one try in each
        m.call('dropone', 500)
    got = state()
    if line['phase'] == 2 or got['phase'] == 2:         # the web keeps the last cell, and so does this
        seen += 1
    for key, value in line.items():
        assert got[key] == value, f'frame {number}: {key} is {got[key]}, not {value}\n{w}\n{got}\n{line}'
    ours = [c & 0xDF if not c & SOLID else c & 128 | 16 for c in m.field()]
    if ours != want:
        k = next(i for i in range(576) if ours[i] != want[i])
        raise SystemExit(f'frame {number}: cell {k % 32},{k // 32} is {ours[k]:#x}, not {want[k]:#x}')
    m.call('draw', 100)
    m.call('hud', 100)
last = lines[-1]
print(f"{len(lines)} frames are the same: {last['stats'][1]} steps, {last['stats'][5]} deaths, {last['stats'][6]} gems, "
      f"{['still playing', 'exploding', 'level done', 'game over'][last['phase']]}")
