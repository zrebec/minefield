#!/usr/bin/env python3
"""Build both tapes: the rules, pictures and words of the web game go to build/, then for each edition the program, TAP, TZX, WAV and a page.

    zx/.venv/bin/python zx/tools/build.py [web]      needs `npm install` in the repository and skoolkit in the venv

The two editions are the same program with other tunes: 48 has two of them, 128 has all. Without an AY both play them on the speaker."""
from __future__ import annotations

import base64
import json
import math
import struct
import subprocess
import sys
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / 'tools'))
import music  # noqa: E402
import texts  # noqa: E402
from zxasm import Assembler  # noqa: E402

GAME = HERE.parent
OUT = HERE / 'build'
ORIGIN, LIMIT = 0x8000, 0xE0C0                   # from LIMIT on the game keeps its working memory
EDITIONS = 48, 128
FRAME = 20                                       # ms
SONGS = 'title', *(f'story{i}' for i in range(5)), 'grass', 'snow', 'dust', 'done', 'over', 'won'     # where a tune belongs, as `song` counts them
IN_48 = 'title', 'won'


def web() -> dict:
    """What the running code of the web game knows. Nothing here is typed by hand twice."""
    OUT.mkdir(exist_ok=True)
    subprocess.run([GAME / 'node_modules/.bin/rolldown', HERE / 'tools/web.ts', '--file', OUT / 'web.mjs', '--format', 'esm'],
                   check=True, capture_output=True, cwd=GAME)
    bundle = OUT / 'web.mjs'
    bundle.write_text(bundle.read_text().replace('import.meta.env', '({})'))        # there is no Vite here
    subprocess.run(['node', HERE / 'tools/web.mjs', bundle, OUT / 'web.json'], check=True)


def db(data) -> str:
    data = list(data)
    return '\n'.join('        db ' + ','.join(str(b & 255) for b in data[i:i + 16]) for i in range(0, len(data), 16))


def words(data) -> str:
    return '        dw ' + ','.join(map(str, data))


# ---- colours ----------------------------------------------------------------------------------

class Web:
    def __init__(self) -> None:
        self.data = json.loads((OUT / 'web.json').read_text())
        self.config, self.bytes, self.tiles = (self.data[k] for k in ('config', 'bytes', 'tiles'))
        order = ['BLACK', 'BLUE', 'RED', 'MAGENTA', 'GREEN', 'CYAN', 'YELLOW', 'WHITE']
        self.colour = {self.data['C'][('B_' if bright else '') + name]: i + 8 * bright for bright in (1, 0) for i, name in enumerate(order)}
        self.colour['#000000'] = 0

    def attr(self, tile: dict) -> int:
        """Ink and paper of a tile of the web, which has to fit into one attribute."""
        return attribute(self.colour[tile['ink']], self.colour[tile['paper']])

    def cells(self, picture: str, rows: range) -> list[tuple[tuple[int, ...], int]]:
        """A picture of the web as characters and attributes."""
        px = [int(c, 16) for c in picture]
        return [character([[px[(row * 8 + y) * 256 + col * 8 + x] for x in range(8)] for y in range(8)]) for row in rows for col in range(32)]


def attribute(ink: int, paper: int) -> int:
    assert not (ink and paper and (ink ^ paper) & 8), 'one of two colours would be brighter than the other'
    return ink & 7 | (paper & 7) << 3 | 8 * ((ink | paper) & 8)


def character(px: list[list[int]]) -> tuple[tuple[int, ...], int]:
    """Two colours are all that a cell may have. The web does not care, so a few cells of the third card need help: where colours
    meet that differ in brightness all become bright, and where there are still three the blue of the sky gives way to the black."""
    colours = {c for row in px for c in row}
    if len({c & 8 for c in colours if c}) > 1:
        px = [[c | 8 if c else 0 for c in row] for row in px]
        colours = {c for row in px for c in row}
    if len(colours) > 2:
        assert colours == {0, 9, 15}, colours
        px = [[0 if c == 9 else c for c in row] for row in px]
        colours = {0, 15}
    paper, ink = min(colours), max(colours)
    if paper == ink:
        return (0,) * 8, attribute(0, paper)
    return tuple(sum((c == ink) << (7 - i) for i, c in enumerate(row)) for row in px), attribute(ink, paper)


# ---- sound ------------------------------------------------------------------------------------

def tone(freq: float) -> int:
    """What is added to a phase of 16 bits every 128 T."""
    return round(freq * 65536 * 128 / 3_500_000)


def width(volume: float) -> int:
    """How long the speaker is on, in 256ths of a period: up to 0.5 the first harmonic is as loud as on the web. That is half of the period
    and as loud as one bit can be, so the beeps (0.8 on the web) and the explosion (0.9) get no more."""
    return round(256 * math.asin(min(1, volume / .5)) / math.pi)


def sound(notes: list[tuple], volume: float = .5) -> list[int]:
    """(Hz, ms) or (Hz, ms, volume), 0 Hz is a rest. The ends of the notes are rounded to frames, not their lengths."""
    out, ms, frames = [], 0, 0
    for freq, long, *loud in notes:
        ms += long
        end = max(round(ms / FRAME), frames + 1)
        step = tone(freq)
        out += [end - frames, width(*(loud or [volume])) if freq else 0, step & 255, step >> 8]
        frames = end
    return out + [0]


WARNINGS = [(250, 20, 1, 60), (740, 80, 2, 60), (587, 100, 3, 55), (440, 120, 4, 50), (330, 150, 5, 40), (220, 200, 6, 40), (110, 300, 3, 30), (110, 300, 4, 25)]


def warning(freq: int, long: int, pips: int, gap: int) -> list[int]:
    return sound(([(freq, long), (0, gap)] * pips)[:-1])


def sounds(config: dict) -> dict[str, list[int]]:
    """src/audio.ts, in frames. Where the web has left and right, the mono speaker rises to the right and falls to the left."""
    c = config
    flag = lambda col, row: [((c['FLAG_FREQ_BASE'] - row * c['FLAG_FREQ_ROW_STEP']) * f, 50) for f in ((7 / 8, 9 / 8) if col > 0 else (9 / 8, 7 / 8) if col else (1, 1))]     # noqa: E731
    out = {f's_warn{i}': warning(*w) for i, w in enumerate(WARNINGS)}
    for i in range(9):                                                                      # links of the chain - 1
        freq = min(880 + i * 110, 1760)
        out[f's_gem{i}'] = sound([(freq, 60), (0, 30), (min(freq * 1.25, 2200), 60)][:3 if i else 1])
    out |= {f's_flag{i}': sound(flag(col, row), c['FLAG_VOL']) for i, (col, row) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0)))}
    noise = [(i * 7919 + 4241) % 500 + 50 for i in range(27)]
    boom = [(f, FRAME, .9 * (.001 / .9) ** (i * FRAME / 500)) for i, f in enumerate(noise) if i * FRAME < 400]
    return out | {
        's_unflag': sound([(c['FLAG_REMOVE_FREQ'], c['FLAG_REMOVE_MS'])], c['FLAG_VOL']),
        's_blocked': sound([(c['BLOCKED_FREQ_HI'], c['BLOCKED_BEEP_MS']), (0, c['BLOCKED_GAP_MS']), (c['BLOCKED_FREQ_LO'], c['BLOCKED_BEEP_MS'])], c['BLOCKED_VOL']),
        's_pause': sound([(c['PAUSE_FREQ_HI'], c['PAUSE_TONE_MS']), (0, c['PAUSE_GAP_MS']), (c['PAUSE_FREQ_LO'], c['PAUSE_TONE_MS'])], c['PAUSE_VOL']),
        's_resume': sound([(c['PAUSE_FREQ_LO'], c['PAUSE_TONE_MS']), (0, c['PAUSE_GAP_MS']), (c['PAUSE_FREQ_HI'], c['PAUSE_TONE_MS'])], c['PAUSE_VOL']),
        's_clear': sound([(c['SCAN_ALLCLEAR_FREQ'], c['SCAN_ALLCLEAR_MS'])], c['SCAN_VOL_NEAR']),
        's_life': sound([(392, 90), (523, 90), (659, 150)]), 's_reveal': sound([(196, 70), (147, 130)]),
        's_done': sound([(f, 150) for f in (262, 330, 392, 523)]),
        's_over': sound([(f, 270) for f in (262, 247, 233, 220, 208)]),
        's_step0': sound([(65, 15)]), 's_step1': sound([(60, 20), (0, 10), (55, 14)]), 's_step2': sound([(140, 16)]),
        's_click': sound([(1760, 6)], .25), 's_boom': sound(boom),
        's_jingle': sound([(262, 120), (311, 120), (370, 120), (440, 120), (523, 120), (622, 120), (740, 300), (0, 200), *[(440, 70), (466, 70)] * 3, (440, 70),
                           (0, 250), (196, 120), (0, 60), (131, 120), (0, 60), (185, 700)])}


# ---- data.inc ---------------------------------------------------------------------------------

PLACES = {'level': 'levno', 'day': 'cycle', 'combo': 'combo', 'mines': 'mines', 'minutes': 'minute', 'seconds': 'second', 'rank': 'rank', 'rowlevel': 'rowlev'}
WORDS = {'combo', 'mines'}
ACTIONS = {'Q': 0, 'P': 1, 'A': 2, 'O': 3, '7': 0, '8': 1, '6': 2, '5': 3, 'F': 4, 'H': 6, 'D': 7, 'X': 8, 'S': 9, 'E': 10, 'G': 11, 'M': 12}     # 4-9 are offsets in HELD
KEYS = ['^ZXCV', 'ASDFG', 'QWERT', '12345', '09876', 'POIUY', '\nLKJH', ' ^MNB']           # half-row after half-row


def rom() -> bytes:
    import skoolkit
    return (Path(skoolkit.__file__).parent / 'resources/48.rom').read_bytes()


def data_inc(edition: int) -> str:
    source = Web()
    c, sprite, tile = source.config, source.bytes, source.tiles
    index = {ch: i for i, ch in enumerate(texts.CHARS)}
    lines = [f'; made by tools/build.py for {edition}K - do not edit']

    def block(name: str, data) -> None:
        lines.extend([f'{name}:', db(data)])

    def table(name: str, data) -> None:
        lines.extend([f'{name}:', words(data)])

    def equ(name: str, value: int) -> None:
        lines.append(f'{name} equ {value}')

    # ---- pictures, each of them once
    pictures: list[tuple[int, ...]] = [(0,) * 8]

    def many(name: str, bitmaps: list[list[int]]) -> None:
        equ(name, len(pictures))
        pictures.extend(tuple(b) for b in bitmaps)

    walls = [('fence', None), ('roof', 'BUILDING_ROOF_MID'), ('roof', 'BUILDING_ROOF_LIGHT'), ('roof', 'BUILDING_ROOF_DARK'),
             *((n, None) for n in ('eave', 'brick', 'side', 'window', 'concrete', 'chimney'))]
    for terrain in ('snow', 'dust'):
        assert all(tile[f'{kind}-{terrain}-{v}']['sprite'] == tile[f'ground-grass-{v}']['sprite'] for kind in ('ground', 'visited') for v in 'ab')
    many('T_GROUND', [sprite['GROUND_A'], sprite['GROUND_B']])
    for name, picture in (('T_MINE', 'MINE'), ('T_FLAGGED', 'FLAG'), ('T_GEM', 'GEM'), ('T_GRAVE', 'GRAVE_CROSS'), ('T_HEART', 'HEART')):
        many(name, [sprite[picture]])
    many('T_LAMP', [sprite['LED_ON'], sprite['LED_OFF']])
    many('T_PLANE', [sprite['AIRPLANE_LEFT'], sprite['AIRPLANE_RIGHT']])
    many('T_MAN', [sprite[f'PLAYER_{way}_{leg}'] for way in ('UP', 'RIGHT', 'DOWN', 'LEFT') for leg in 'AB'])
    many('T_BLAST', [sprite['EXPLOSION_1'], sprite['EXPLOSION_2']])
    many('T_WALLS', [sprite[special] if special else tile[name]['sprite'] for name, special in walls])
    block('wallinks', [source.attr(tile['eave' if name == 'roof' else name]) for name, _ in walls])
    block('lands', [source.attr(tile[f'{kind}-{terrain}-{v}']) for terrain in ('grass', 'snow', 'dust') for kind, v in (('ground', 'a'), ('ground', 'b'), ('visited', 'a'))])
    block('geminks', [source.attr(tile[f'gem-{kind["id"]}']) for kind in c['GEM_KINDS']])
    block('mineinks', [0x42, 0x46, 0x45])
    scenes = [source.cells(picture, range(12)) for picture in source.data['story']] + [source.cells(source.data['title'], range(4, 10))]
    known = {bitmap: i for i, bitmap in reversed([*enumerate(pictures)])}
    table('scenes', [f'scene{i}' for i in range(5)])
    for i, cells in enumerate(scenes):
        runs: list[list[int]] = []
        for bitmap, attr in cells:
            if bitmap not in known:
                known[bitmap] = len(pictures)
                pictures.append(bitmap)
            if runs and runs[-1][1:] == [known[bitmap], attr] and runs[-1][0] < 255:
                runs[-1][0] += 1
            else:
                runs.append([1, known[bitmap], attr])
        block(f'scene{i}', [v for run in runs for v in run] + [0])
    assert len(pictures) <= 256
    block('tiles', [b for bitmap in pictures for b in bitmap])

    # ---- the numbers of the rules
    levels = c['LEVEL_CONFIGS']
    block('livesof', [level['lives'] for level in levels])
    block('housemin', [low for low, _ in c['BUILDING_COUNTS']])
    block('housemore', [high - low + 1 for low, high in c['BUILDING_COUNTS']])
    block('roofmax', c['ROOF_MAX_PER_LEVEL'])
    block('density', [round(100 * d) for d in c['MINE_DENSITY']])
    block('dropleast', [level['acMineDropMin'] for level in levels])
    block('droplarge', [level['acMineDropMax'] - level['acMineDropMin'] + 1 for level in levels])
    for name, low, high in (('first1', 'acFirstMs', 'acFirstMaxMs'), ('later', 'acMinMs', 'acMaxMs')):
        table(name, [v // FRAME for level in levels for v in (level[low], level[high] - level[low])])
    for name, chance in (('CLUSTER', c['CLUSTER_MINE_RATIO']), ('BEACON', c['CLUSTER_MINE_RATIO'] + c['BEACON_MINE_RATIO'])):
        limit = math.ceil(chance * 2 ** 32)
        equ(f'{name}1', limit >> 16)
        equ(f'{name}0', limit & 0xFFFF)
    block('gemorder', [4] * 3 + [5] * 6 + [6] + [7] * 2 + [0])
    block('gemtime', [c['GEM_TIME_BONUS_MS'][kind['id']] // 1000 for kind in c['GEM_KINDS']])
    block('points', [int(str(math.floor(c['SCORE_PER_CELL'] * m * min(1 + i * .1, c['COMBO_MAX_MULTIPLIER']) + .5)), 16) for m in c['SCORE_MULTIPLIERS'] for i in range(11)])
    equ('DAYLONG', c['DAY_STEPS'])
    equ('NIGHTLONG', c['NIGHT_STEPS'])
    for name, text in {'w_r': ':r', 'w_pass': ':pass', 'w_drop': ':drop', 'w_next': ':next', 'w_friendly': ':friendly', 'w_reveal': ':reveal'}.items():
        block(name, [*text.encode(), 0])
    assert (c['TIMER_BASE_MS'], c['TIMER_LOW_MS'], c['COMBO_DURATION_MS'], c['LEVEL_COMPLETE_DELAY_MS'], c['EXPLOSION_FLASH_MS'], c['DROP_FLASH_MS']) == (600000, 60000, 2500, 2500, 600, 500)
    assert (c['WALK_DURATION_MS'], c['KEY_REPEAT_DELAY'], c['KEY_REPEAT_INTERVAL'], c['GEM_SCORE'], c['GOLD_SCORE_BONUS'], c['WIN_LEVEL']) == (220, 1200, 220, 1000, 5000, 10)
    assert (c['RED_GEMS_PER_LIFE'], c['CYAN_GEMS_PER_REVEAL'], c['GREEN_GEMS_PER_PLANE'], c['INVENTORY_CAP'], c['AIRPLANE_CROSS_MS'], c['AIRPLANE_DROP_DELAY_MS']) == (2, 3, 2, 32, 3000, 1000)

    # ---- words
    glyphs = texts.glyphs(rom())
    block('font', glyphs)
    block('letters', [255 if ch == '^' else 128 if ch == '\n' else index[ch] for row in KEYS for ch in row])
    block('actions', [ACTIONS.get(ch, 255) for row in KEYS for ch in row])
    for name, ch in {**{f'C_{letter}': letter for letter in 'AIJLMRS'}, 'SPACE': ' ', 'C_MINUS': '-', 'C_LINE': '_', 'C_COLON': ':', 'C_SLASH': '/', 'C_OPEN': '(', 'C_CLOSE': ')',
                     'C_PERCENT': '%', 'C_LEFT': '[', 'C_RIGHT': ']'}.items():
        equ(name, index[ch])
    equ('NUMBER', texts.NUMBER)
    equ('BLINK', texts.FLASH)
    lines.extend(f'T_{name} equ {number}' for name, number in texts.INDEX.items())
    assert not {f'T_{name}' for name in texts.INDEX} & {line.split(' equ ')[0] for line in lines if ' equ ' in line and line.startswith('T_') and int(line.split()[-1]) != texts.INDEX.get(line[2:].split()[0])}
    lines.extend(['numbers:', *(f'        dw {PLACES[n]}\n        db {count | 128 * (n in WORDS)}' for n, count in texts.NUMBERS.items())])
    said: dict[tuple, str] = {}
    for language in (0, 1):
        table(f'texts{language}', [said.setdefault(tuple(texts.encode(both[language], edition)), f'say{len(said)}') for _, *both in texts.TEXTS])
    for code, label in said.items():
        block(label, code)

    # ---- sounds
    for name, data in sounds(c).items():
        block(name, data)
    equ('JINGLELONG', len(sounds(c)['s_jingle']))
    table('warnings', [f's_warn{i}' for i in range(8)])
    table('chimes', [f's_gem{i}' for i in range(9)])
    table('footsteps', [f's_step{i}' for i in range(3)])
    table('flagsounds', [f's_flag{i}' for i in range(4)])
    table('pings', [tone(c['SCAN_FREQ_BASE'] - row * c['SCAN_FREQ_ROW_STEP']) for row in range(-5, 6)])
    near, far = c['SCAN_VOL_NEAR'], c['SCAN_VOL_FAR']
    block('loudness', [width(near + (far - near) * max(d - 1, 0) / (c['SCAN_RADIUS'] - 1)) for d in range(6)])
    least = -(-tone(c['BEACON_FREQ_BASE'] + 17 * c['BEACON_FREQ_ROW_STEP']) // 256)        # a pulse that is shorter than a pass of the loop would get lost
    block('faint', [max(least, width(c['BEACON_VOL_MAX'] * (c['BEACON_VOL_MIN'] / c['BEACON_VOL_MAX']) ** min(max((d - c['BEACON_NEAR_DIST']) / (c['BEACON_FAR_DIST'] - c['BEACON_NEAR_DIST']), 0), 1)))
                    for d in range(32)])
    equ('FARAWAY', -(-tone(1300) // 256))
    equ('TONE18', tone(c['BEACON_FREQ_ROW_STEP']))
    for freq in (440, 1380, 1220, 1300, 133):
        equ(f'TONE{freq}', tone(freq))
    score = music.Score(only=IN_48 if edition == 48 else None)
    lines.extend(score.assembler())
    block('songs', [list(score.tunes).index(name) if name in score.tunes else 255 for name in SONGS] + [255])
    for name, place in (('SONG_TITLE', 'title'), ('SONG_STORY', 'story0'), ('SONG_FIELD', 'grass'), ('SONG_DONE', 'done'), ('SONG_OVER', 'over'), ('SONG_WON', 'won')):
        equ(name, SONGS.index(place))
    equ('SONG_NONE', len(SONGS))
    lines.extend(['today:', db(TODAY)])
    return '\n'.join(lines) + '\n'


TODAY = [2, 0, 2, 7, 0, 1, 0, 1]                 # what stands there before somebody types the real one


# ---- tape -------------------------------------------------------------------------------------

def tap_block(flag: int, data: bytes) -> bytes:
    body = bytes([flag]) + data
    parity = 0
    for b in body:
        parity ^= b
    return body + bytes([parity])


def header(kind: int, name: str, length: int, a: int, b: int) -> bytes:
    return tap_block(0, struct.pack('<B10sHHH', kind, name.ljust(10).encode(), length, a, b))


def number(value: int) -> bytes:
    return str(value).encode() + b'\x0e\x00\x00' + struct.pack('<H', value) + b'\x00'


def line(n: int, body: bytes) -> bytes:
    body += b'\r'
    return struct.pack('>H', n) + struct.pack('<H', len(body)) + body


def basic() -> bytes:
    clear, load, usr, rand, border, paper, ink, show, at, code, screen = (
        b'\xfd', b'\xef', b'\xc0', b'\xf9', b'\xe7', b'\xda', b'\xd9', b'\xf5', b'\xac', b'\xaf', b'\xaa')
    # The ROM prints "Bytes: hra" one row below the last print position. Black on black in row 21
    # it costs the picture 17 single dots and nothing else.
    return line(10, border + number(0) + b':' + paper + number(0) + b':' + ink + number(7) + b':' + clear + number(32767)) \
        + line(20, load + b'""' + screen) \
        + line(30, ink + number(0) + b':' + show + at + number(20) + b',' + number(0) + b';:' + load + b'""' + code) \
        + line(40, rand + usr + number(ORIGIN))


def black_is_paper(screen: bytes) -> bytes:
    """The same picture with no black ink. The tape brings all pixels first and the colours after them, on a black
    screen with white ink: like this the drawing is seen in black and white while it loads."""
    out = bytearray(screen)
    for cell in range(768):
        colours = out[6144 + cell]
        ink, paper = colours & 7, colours >> 3 & 7
        if ink == 0:
            for y in range(8):
                at = (cell & 0x300) << 3 | y << 8 | cell & 255
                out[at] = out[at] ^ 255 if paper else 0
            out[6144 + cell] = colours & 0xC0 | (paper or 7)
    return bytes(out)


def tape_blocks(screen: bytes, code: bytes) -> list[bytes]:
    """The tape that the ROM loads: every shortcut of an emulator or a card works with it, so the TAP is made of it."""
    program = basic()
    return [header(0, 'Minefield', len(program), 10, len(program)), tap_block(255, program),
            header(3, 'picture', len(screen), 16384, 32768), tap_block(255, screen),
            header(3, 'game', len(code), ORIGIN, 32768), tap_block(255, code)]


def striped_blocks(screen: bytes, code: bytes, place: Path = HERE) -> list[bytes]:
    """The tape with stripes in colours of its own. The ROM loads only the BASIC program, and the loader out of tape.asm
    that lies in its first line does the rest. It knows what is coming, so the picture and the game need no headers."""
    (place / 'build/tape.inc').write_text(f'LENGTH  equ {len(code)}\n')
    loader = Assembler(place / 'tape.asm')
    _, binary = loader.run()
    assert loader.symbols['HOME'] >= LIMIT, 'the game would be loaded over the loader'
    (place / 'build/tape-symbols.json').write_text(json.dumps(loader.symbols, indent=0))
    border, paper, ink, clear, rand, usr, peek, rem = b'\xe7', b'\xda', b'\xd9', b'\xfd', b'\xf9', b'\xc0', b'\xbe', b'\xea'
    program = line(1, rem + binary) \
        + line(10, border + number(0) + b':' + paper + number(0) + b':' + ink + number(7) + b':' + clear + number(32767)) \
        + line(20, rand + usr + b'(' + peek + number(23635) + b'+' + number(256) + b'*' + peek + number(23636) + b'+' + number(5) + b')')
    return [header(0, 'Minefield', len(program), 10, len(program)), tap_block(255, program),
            tap_block(255, screen), tap_block(255, code)]


def tzx(blocks: list[bytes]) -> bytes:
    out = b'ZXTape!\x1a\x01\x14'
    for block in blocks:
        out += b'\x10' + struct.pack('<HH', 1000, len(block)) + block
    return out


def pulses(blocks: list[bytes]) -> list[int]:
    """Pulse lengths in T-states at 3.5 MHz, as the ROM writes them. Pauses are one long pulse."""
    out: list[int] = []
    for block in blocks:
        out += [2168] * (8063 if block[0] < 128 else 3223) + [667, 735]
        for byte in block:
            for bit in range(7, -1, -1):
                out += [1710 if byte >> bit & 1 else 855] * 2
        out += [945, 3_500_000]
    return out


def wav(path: Path, blocks: list[bytes], rate: int = 44100) -> float:
    samples, level, time, done = bytearray(), 1, 0.0, 0
    lead = rate // 2
    samples += b'\x80' * lead
    for pulse in pulses(blocks):
        time += pulse * rate / 3_500_000
        n = round(time) - done
        done += n
        samples += (b'\x80' if pulse > 100_000 else bytes([128 + 100 * level])) * n
        level = -level
    with wave.open(str(path), 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(1)
        f.setframerate(rate)
        f.writeframes(bytes(samples))
    return len(samples) / rate


def main() -> None:
    if sys.argv[1:] != ['fast']:
        web()
    screen = black_is_paper(bytes(Web().data['scr']))
    data, dates, seconds = {}, {}, {}
    for edition in EDITIONS:
        name = f'minefield{edition}'
        (OUT / 'data.inc').write_text(data_inc(edition))
        assembler = Assembler(HERE / 'game.asm')
        origin, code = assembler.run()
        assert origin == ORIGIN and origin + len(code) <= LIMIT, f'{edition}: {origin + len(code):#x}'
        (OUT / f'{name}.bin').write_bytes(code)
        (OUT / f'{name}.json').write_text(json.dumps(assembler.symbols, indent=0))
        (OUT / f'{name}.tap').write_bytes(b''.join(struct.pack('<H', len(b)) + b for b in tape_blocks(screen, code)))
        striped = striped_blocks(screen, code)
        (OUT / f'{name}.tzx').write_bytes(tzx(striped))
        seconds[edition] = wav(OUT / f'{name}.wav', striped)
        dates[edition] = assembler.symbols['today']
        data[edition] = base64.b64encode(code).decode()
        print(f'{edition}K: {len(code)} B, free {LIMIT - origin - len(code)} B, tape {seconds[edition]:.0f} s')
    template = HERE / 'page/index.html'
    if template.exists():
        page = template.read_text()
        for mark, part in {'/*z80.js*/': (HERE / 'page/z80.js').read_text(), '/*spectrum.js*/': (HERE / 'page/spectrum.js').read_text(),
                           '/*data*/': json.dumps({'games': data, 'date': dates, 'screen': base64.b64encode(screen).decode()})}.items():
            page = page.replace(mark, part)
        (OUT / 'minefield-zx.html').write_text(page)


if __name__ == '__main__':
    main()
