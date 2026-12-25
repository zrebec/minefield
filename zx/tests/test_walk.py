#!/usr/bin/env python3
"""Through the whole game as somebody with a tape and a keyboard: every screen, every text, every tune at its place.

    test_walk.py <sk or en> [48, 128 or 'Didaktik M']

The title, the date, the story, the pages of the pause, a level from one fence to the other, the next one until the last life is gone,
the name and the table, a run without a date, and in the end the victory. On a 48K it writes build/walk-<language>.json, the keys and
what must be seen after each of them, for test_second.py and test_page.mjs."""
import json
import re
import sys
from collections import deque
from hashlib import md5

from play import BUILD, MAP, Machine, photo
from build import SONGS, rom
from texts import CHARS, INDEX, TEXTS, glyphs, parts, worded

language = sys.argv[1]
kind = sys.argv[2] if len(sys.argv) > 2 else '48'
DATE = '2026-12-25'
shapes = glyphs(rom())
LETTERS = {bytes(shapes[8 * i:8 * i + 8]): c for i, c in reversed([*enumerate(CHARS)])}
m, tape = Machine(kind), []
places = [*SONGS] if kind == '128' else ['title', 'won']


def rows():
    scr = m.screen()
    return [''.join(LETTERS.get(bytes(scr[(r & 24) << 8 | (r & 7) << 5 | c | y << 8] for y in range(8)), '~') for c in range(32)) for r in range(24)]


def pattern(name):
    """A text as a regular expression: numbers are any digits."""
    text = worded(TEXTS[INDEX[name]][1 if language == 'sk' else 2], 128 if kind == '128' else 48)
    return [''.join(re.escape(v).replace('\\ ', ' ') if what == 'text' else r'\d+' if what == 'number' else '' for what, v in parts(line)).strip() for line in text.split('\n')]


def sees(*names):
    seen = rows()
    for name in names:
        for line in pattern(name):
            assert any(re.search(line, row) for row in seen), f'{name} {line!r} is not on the screen:\n' + '\n'.join(seen)


def sings(name):
    if name not in places:
        name = None
    now = m.v('playing')
    assert (None if now == 255 else places[now]) == name, f'tune {now} plays, not {name}'


def press(key, down=5, up=8, ours=False):
    """`ours`: not for the other emulators"""
    m.tap(key, down, up)
    if not ours:
        tape.append([key, down, up, None])


def wait(frames, still=False):
    """Nothing is pressed. `still`: what is on the screen now does not move, so every emulator has to show the same."""
    m.frames(frames)
    tape.append(['-', frames, 0, md5(m.screen()).hexdigest() if still else None])


def framed(colour):
    """The border has this colour, also while the speaker clicks."""
    seen = set(m.ports.border[-60:]) if kind != '128' else {m.ports.border[-1]}
    assert seen == {colour}, f'the border: {seen}, not {colour}'


def path(goal=None):
    """Directions from where he stands to the exit without a mine, or onto the nearest mine."""
    field, start = m.field(), m.word('cellp') - MAP
    seen, queue = {start: ''}, deque([start])
    while queue:
        at = queue.popleft()
        c, r = at % 32, at // 32
        if goal == 'mine' and field[at] & 8 or goal != 'mine' and at == m.v('exit') * 32 + 31:
            return seen[at]
        for key, dc, dr in ('Q', 0, -1), ('P', 1, 0), ('A', 0, 1), ('O', -1, 0):
            n = at + dc + 32 * dr
            if 0 <= c + dc < 32 and 0 <= r + dr < 18 and n not in seen and not field[n] & 16 and (goal == 'mine' or not field[n] & 8):
                seen[n] = seen[at] + key
                queue.append(n)
    raise SystemExit('there is no way')


# the title, the languages, the music
m.until('title.key', 5000)
m.frames(20)
sings('title')
framed(1)
language, wanted = 'en', language
sees('TITLE', 'KIND', *(f'HOW{i}' for i in range(6)), 'START', 'OTHER', 'RIGHTS')
if wanted == 'sk':
    press('L', 5, 45)
    language = 'sk'
wait(5, True)
sees('TITLE', 'KIND', *(f'HOW{i}' for i in range(6)), 'START', 'OTHER', 'RIGHTS')
before = md5(m.screen()).digest()
press('M', 5, 10)
assert m.v('quiet') == 1
press('M', 5, 10)
assert m.v('quiet') == 0 and md5(m.screen()).digest() == before

# the date
press('_', 5, 30)
wait(5, True)
sees(*(f'DATE{i}' for i in range(6)))
for key in '2027':
    press(key)
press('c0')                                                 # CAPS SHIFT and 0 take one back
press('6')
for key in '0230':
    press(key)
press('e', 5, 15)
wait(5, True)
sees('NODAY')
for key in DATE.replace('-', ''):
    press(key)
assert DATE in rows()[9]
press('e', 5, 10)

# the story: a key for the whole card, a key for the next one
wait(120)
for card in range(5):
    sings(f'story{card}')
    press('e' if card % 2 else 'A', 5, 45)
    wait(5, True)
    sees(f'CHAPTER{card}', f'CARD{card}', 'SKIP')
    framed(1)
    press('A', 5, 60)
wait(450)

# the first level: a flag, the sonar, the pause
sees('TIME', 'SCORE', 'MINES', 'IDLE', 'DAY', 'LIVES')
assert m.v('runs') == 0 and m.v('level') == 0
sings('grass')
wait(5, True)
for key in 'DEG':
    press(key, 5, 100)
flags = m.word('flagged')
press('F', 5, 20)
wait(5, True)
press('sP', 5, 20)                                          # the same cell: the flag goes
assert m.word('flagged') == flags + 1 and not any(v & 128 for v in m.field())
before = md5(m.screen()).digest()                           # the help can be read before the first step, while the clock stands
press('H', 5, 20)
wait(5, True)
sees('PAUSED', 'PAGE0', 'LEAF')
press('H', 5, 40)
assert m.v('runs') == 0 and m.word('tsec') == 600 and md5(m.screen()).digest() == before
steps = 0
while m.v('exit') * 32 + 31 != m.word('cellp') - MAP:       # he looks at every step, for a plane may have been there
    press(path()[0], 5, 15)
    steps += 1
    assert steps < 100
    if steps == 15:
        wait(60)
        press('H', 5, 20)
        for page, last in enumerate((10, 6, 10)):
            wait(5, True)
            sees('PAUSED', f'PAGE{page}', 'LEAF', 'KEEP', *(f'HELP{page}_{n}' for n in range(last + 1) if (page, n) != (1, 4)))
            press('P', 5, 20)
        press('O', 5, 20)
        sees('PAGE2')
        press('H', 5, 40)
        assert m.v('runs') == 1
assert m.v('lives') == 3 and m.v('phase') == 0
m.ports.key = 'P'                                           # out through the gap
m.until('finished', 1000)
m.ports.key = ''
tape.append(['P', 5, 9, None])
m.frames(15)
sees('DONE', 'POINTS', 'READY')
sings('done')
points = ''.join(f'{m.v("score", i):02x}' for i in range(3)).lstrip('0')
m.until('main', 12000)
tape.append(['-', 600, 0, None])
wait(20, True)
assert m.v('level') == 1 and m.v('runs') == 0 and m.v('phase') == 0
sings('grass')

# the second one: onto mines until it is over
for life in 3, 2, 1:
    assert m.v('lives') == life
    while m.v('phase') == 0:
        press((path('mine') or 'P')[0], 5, 15, True)
    m.until('over' if life == 1 else 'exploding.again', 1500)
m.frames(90)
sees('OVER', 'POINTS', 'S_TIME', 'S_LEVEL', 'S_STEPS', 'S_BACK', 'S_COMBO', 'S_DEATHS', 'S_GEMS', 'S_FLAGS', 'S_HITS', 'ANYKEY')
sings('over')
seen = rows()
assert '2/10' in ''.join(seen) and re.search(r'\b3\b', next(r for r in seen if re.search(pattern('S_DEATHS')[0], r)))
press('_', 5, 20, True)
sees(*(f'NAME{i}' for i in range(4)))
for key in 'F', 'O', '0', 'c0', 'c7', '_', 'X', '7':          # DELETE takes the 0 away, an arrow, SPACE and a fourth one do nothing
    press(key, 5, 8, True)
press('e', 5, 20, True)
m.frames(620)
points = int(points)
sees('BEST', 'KEEP', 'RANK', 'ROWLEVEL')
line = next(r for r in rows() if '1.' in r)
assert re.search(r'1\. +FOX +(\d+) +LVL:2 +12-25', line) and int(line.split()[2]) >= points, line
sings('title')
m.frames(20)
framed(1)
m.frames(500)
sees('HOW0')

# without a date: another field every time, nothing for the table
fields = set()
for run in range(2):
    m.ports.key = 'R'
    m.until('sow', 1000)
    m.ports.key = ''
    sees('SOWING')
    m.until('main', 15000)
    m.frames(10)
    assert m.v('daily') == 0 and m.v('runs') == 0
    sees('RANDOM')
    hidden = m.screen()
    press('D', 5, 100, True)
    assert m.v('peek') == 1 and m.screen() != hidden, 'D shows nothing'
    fields.add(bytes(v & 15 for v in m.field()))
    press(path()[0], 5, 30, True)
    assert m.v('peek') == 0
    press('H', 5, 20, True)
    press('X', 5, 30, True)
    m.frames(30)
    sees('TITLE', 'START')
assert len(fields) == 2

# the last level is done
press('_', 5, 20, True)
sees('DATE0')
press('e', 5, 20, True)
m.until('main', 15000)
m.frames(5)
m.poke('level', 9)
m.poke('score', 0x12, 0x34, 0x56)
m.poke('phase', 2)
m.until('won', 9000)
m.frames(90)
sees('WON0', 'WON1', 'WON2', 'S_TIME', 'S_HITS', 'ANYKEY')
sings('won')
press('M', 5, 20, True)
assert m.v('quiet') == 1, 'M ends the last picture'
press('M', 5, 20, True)
press('A', 5, 20, True)
sees('NAME0')
for key in '007':
    press(key, 5, 8, True)
press('e', 5, 20, True)
m.frames(620)
table = [r for r in rows() if 'LVL:' in r]
assert len(table) == 2 and re.search(r'1\. +007 +123456 +LVL:10 +12-25', table[0]) and 'FOX' in table[1], table
if kind == '48':
    (BUILD / f'walk-{language}.json').write_text(json.dumps(tape))
print(f'{kind} {language}: from the title to the victory and back, {len(tape)} screens for the others')
