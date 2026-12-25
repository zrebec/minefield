#!/usr/bin/env python3
"""The screen of a level against the picture that the web game draws of the same moment, every pixel and its colour.

    test_picture.py <file of trace.mjs with pictures> <date> <level> [sk] [number of green gems he brings along]

In the field only the man and the planes may differ: on the web they lie over the ground pixel by pixel, on the Spectrum the cells that
they touch belong to them. Below the field the letters have another shape (the ROM's), but each cell has to have the same colours,
what is written there has to be what the rules say, and the banner of a plane stands one row higher."""
import collections
import json
import sys

from play import Machine, photo
from play import BUILD, MAP
from texts import CHARS, glyphs
from build import rom

path, date, level = sys.argv[1:4]
language = 'sk' if 'sk' in sys.argv else 'en'
m = Machine(bare=True)
m.memory[0xF000:0xF600] = [0] * 0x600
texts = m.sym['texts0' if language == 'sk' else 'texts1']
m.poke('lang', texts & 255, texts >> 8)
m.call('setupint')
m.poke('speaker', 0)
m.poke('date', *(int(c) for c in date if c != '-'))
m.poke('daily', 1)
m.poke('level', int(level))
m.call('sow')
m.poke('told', 9)
m.poke('playing', 255)
m.poke('bag', 0, 0, 0, int(sys.argv[-1]) if len(sys.argv) > 4 and sys.argv[-1] != 'sk' else 0)
m.sim.registers[24] = m.sym['enter']
assert m.go(m.sym['main'], 5000, False)
shapes = glyphs(rom())
LETTERS = {bytes(shapes[8 * i:8 * i + 8]): c for i, c in reversed([*enumerate(CHARS)])}
SHORT = {'sk': {'TIME': 'ČAS', 'SCORE': 'SKÓRE', 'MINES': 'MÍNY', 'DAY': 'DEŇ', 'NGT': 'NOC', 'LIVES': 'ŽIV', 'COMBO': 'KOMBO', 'SCOUT': 'PRIES'}}


def pixels(scr):
    out = []
    for r in range(24):
        for c in range(32):
            a = scr[0x1800 + r * 32 + c]
            bright = a >> 3 & 8
            ink, paper = (v and v + bright for v in (a & 7, a >> 3 & 7))
            out.append([ink if scr[(r & 24) << 8 | (r & 7) << 5 | c | y << 8] >> (7 - x) & 1 else paper for y in range(8) for x in range(8)])
    return out


def written(scr, row):
    return ''.join(LETTERS.get(bytes(scr[(row & 24) << 8 | (row & 7) << 5 | c | y << 8] for y in range(8)), '~') for c in range(32))


def say(word):
    return SHORT.get(language, {}).get(word, word)


def below(line):
    """What stands in the rows 19-23, as far as it is text."""
    seconds = line['left'] // 50
    night = line['night']
    right = '' if line['phase'] == 1 else say('SCOUT') if line['runs'] == 0 else f"{say('COMBO')}:×{line['combo']}" if line['combo'] > 1 else f'LVL:{int(level) + 1}'
    return [f"{say('TIME')} {seconds // 60}:{seconds % 60:02d}", f"{say('SCORE')}:{line['score']:05d}", f"{say('MINES')}:{line['mines']:03d}",
            f"{say('NGT' if night else 'DAY')}:{line['cycle']:02d}", f"{say('LIVES')}:"], right


pictures, banners, flashes, only, wrong = 0, 0, 0, collections.Counter(), []
for number, line in enumerate(json.loads(row) for row in open(path)):
    w = line['w']
    m.poke('pimm', w.get('dir', 0), 0, 0, 0, w.get('flag', 0), w.get('dirflag', 0), w.get('pause', 0) if m.v('runs') else 0, 0, 0)
    m.poke('said', 0)
    m.call('step', 500)
    while m.v('fallen') == 2:
        m.call('dropone', 500)
    m.call('draw', 100)
    m.call('hudall', 500)
    if 'shot' not in line or line['phase'] > 1:
        continue
    pictures += 1
    screen = m.screen()
    ours, shot = pixels(screen), line['shot']
    web = [[int(shot[(r * 8 + y) * 256 + c * 8 + x], 16) for y in range(8) for x in range(8)] for r in range(24) for c in range(32)]
    if line['phase'] == 1 and m.v('flash') // 5 % 2 == 0:   # the flash: on the web 85 % white, here all of it
        assert all(set(cell) == {15} for cell in ours[:18 * 32]), f'frame {number}: no flash'
        ours[:18 * 32], flashes = web[:18 * 32], flashes + 1
    own = {}
    c, r = line['at'] % 32, line['at'] // 32
    for cell in {(c, r), (c + [0, 1, 0, -1][line['face']], r + [-1, 0, 1, 0][line['face']])} if line['walks'] else {(c, r)}:
        own[cell] = 'the man'
    for plane in line['enemy'], line['friend']:
        if plane:
            left = plane[0] // 25 // 8
            own |= {(x, plane[2]): 'a plane' for x in range(left - 1, left + 5)}
    if line['runs'] == 2:                                   # the pause covers the field with its own page
        own |= {(x, y): 'the pause' for x in range(32) for y in range(18)}
    for k in range(18 * 32):
        if ours[k] != web[k]:
            what = own.get((k % 32, k // 32))
            if what:
                only[what] += 1
            else:
                wrong.append(f'frame {number}: cell {k % 32},{k // 32} {ours[k][:16]} not {web[k][:16]} is {m.memory[MAP + k]:#x}')
    if [k for k in range(18 * 32, 19 * 32) if ours[k] != web[k]] and not (line['enemy'] or line['friend']):
        wrong.append(f'frame {number}: the bag')
    rows, right = below(line)
    for r, text in enumerate(rows, 19):
        got = written(screen, r)
        banner = line['enemy'] and '** AIRCRAFT **' or line['friend'] and '**  RECON  **'
        if banner and r == 19:                              # the web puts it over the detector, here both are to be seen
            banners += 1
            if got[18:].rstrip() != {'en': banner, 'sk': {'** AIRCRAFT **': '** LIETADLO **'}.get(banner, '** PRIESKUM **')}[language]:
                wrong.append(f'frame {number}: {got!r} without {banner}')
        if not got.startswith(text) or r == 21 and not got.rstrip().endswith(right):
            wrong.append(f'frame {number}: {got!r}, not {text!r} {right!r}')
        for c in range(32):
            a, b = set(ours[r * 32 + c]), set(web[r * 32 + c])
            if a != b and not (banner and (r == 19 and c > 17 or r == 20 and c > 8)):
                wrong.append(f'frame {number}: colours {a} at {c},{r}, not {b}')
if wrong:
    photo(screen, BUILD / 'picture.png')
    sys.exit('\n'.join([*wrong[:12], f'{len(wrong)} are wrong']))
print(f'{pictures} pictures are the same, but for {dict(only)} cells, {flashes} flashes and the place of {banners} banners')
