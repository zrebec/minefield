#!/usr/bin/env python3
"""A whole level played on the keyboard of the machine that loaded the tape, at its real speed, next to the web game.

    test_session.py <file of trace.mjs, played by a human> <date> [48, 128 or 'Didaktik M'] [sk or en]

The keys go down where the player of the trace wanted them. After every round of the main loop the Spectrum has to be in the state of
the web, so no round may be late: the speaker, the music and the colours have to leave enough time for the rules."""
import json
import sys

from play import MAP, Machine

path, date = sys.argv[1:3]
kind = sys.argv[3] if len(sys.argv) > 3 else '48'
language = sys.argv[4] if len(sys.argv) > 4 else 'en'
lines = [json.loads(line) for line in open(path)]
m = Machine(kind)
m.until('title.key', 5000)
m.frames(5)
if language == 'sk':
    m.tap('L', up=25)
m.tap('_', up=20)
for digit in date.replace('-', ''):
    m.tap(digit)
m.tap('e', up=20)
for _ in range(10):                                     # the story: a key for the rest of the text, another one for the next card
    m.tap('A', up=20)
m.until('main', 15000)
waits, late, slow, busy = 0, 0, 0, []


def bcd(*values):
    return int(''.join(f'{v:02x}' for v in values))


def state():
    v, w = m.v, m.word
    return dict(phase=v('phase'), runs=v('runs'), at=w('cellp') - MAP, face=v('face'), walks=int(v('walk') > 0), buffer=v('buffer'), lives=v('lives'),
                score=bcd(*(v('score', i) for i in range(3))), bag=[v('bag', i) for i in range(4)], left=w('tsec') * 50 + v('tsub'), combo=w('combo'),
                night=v('night'), cycle=v('cycle'))


KEYS = {'dir': 'QPAO', 'flag': 'F', 'pause': 'H'}


def keys(w):
    if 'dirflag' in w:
        return 's' + 'QPAO'[w['dirflag'] - 1]
    for name, letters in KEYS.items():
        if w.get(name):
            return letters[w[name] - 1]
    return ''


m.until('step')
m.until('sync')
for number, line in enumerate(lines):
    w = line['w']
    m.ports.key = keys(w)                               # the next interrupt sees it, so nobody presses it while there are rounds to catch up with
    if m.ports.key and m.v('ticks') != m.v('seen'):
        waits += 1
        m.poke('seen', m.v('ticks'))
    m.until('step')
    m.ports.key = ''
    start = m.sim.registers[25]
    m.until('main.rules')
    got = state()
    for key in got:
        assert got[key] == line[key], f'round {number}: {key} is {got[key]}, not {line[key]}\n{w}\n{got}\n{ {k: line[k] for k in got} }'
    if line['phase'] > 1:
        break
    m.until('sync')
    busy.append((m.sim.registers[25] - start) / m.frame)
    lag = (m.v('ticks') - m.v('seen')) & 255
    late += lag > 0
    slow = max(slow, lag)
    if lag and '-v' in sys.argv:
        print(number, w, f'{busy[-1]:.2f}', line)
busy.sort()
print(f'{kind} {language}: {number + 1} rounds as on the web, {late} of them late, at most {slow} behind, {waits} keys had to wait for that; half of them take {busy[len(busy) // 2]:.0%} of a frame, 99 % less than {busy[len(busy) * 99 // 100]:.0%}, the longest {busy[-1]:.0%}')
