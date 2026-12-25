#!/usr/bin/env python3
"""A run goes onto a tape and comes back on another machine that has just been switched on.

    test_save.py game <file of trace.mjs> <date> <level> [{"red": 1, ..., "left": ms}]
        Somebody plays the web game, see test_rules.py. At a dozen moments the Spectrum saves the run and is switched off, another one loads
        it and goes on, and every frame still has to be that of the web, which knows nothing of all this.
    test_save.py keys <machine that saves> <machine that loads> [sk or en]
        The whole way by keyboard and screen, with the original ROM: the pause, the tape, the pause again, the table.
    test_save.py tape
        Other files on the tape, damaged ones, one that somebody has changed, SPACE at any moment.

What is recorded are the edges at the MIC socket, what is loaded are these edges at EAR."""
import itertools
import json
import random
import sys
from hashlib import md5

from play import MAP, VARS, Machine, Tape
import build  # noqa: E402 - play.py knows where it is
from texts import CHARS, INDEX, TEXTS, glyphs, parts  # noqa: E402

SECOND = 3_500_000
SHAPES = glyphs(build.rom())
LETTERS = {bytes(SHAPES[8 * i:8 * i + 8]): c for i, c in reversed([*enumerate(CHARS)])}


class Languages(dict):
    def __missing__(self, m):
        return 0


SK = Languages()                                            # 1 = this machine speaks Slovak


def pulses(m, since=0):
    """The lengths of what MIC has written since then."""
    times = [t for t, _ in m.ports.mic if t > since]
    return [b - a for a, b in itertools.pairwise(times)] + [SECOND // 1000]


def blocks(lengths):
    """What the ROM would make of these pulses."""
    out, i = [], 0
    while i < len(lengths):
        run = i
        while i < len(lengths) and 1900 < lengths[i] < 2500:
            i += 1
        if i - run < 256:
            i += 1
            continue
        i, bits = i + 2, []
        while i + 1 < len(lengths) and lengths[i] + lengths[i + 1] < 4000:
            bits.append(lengths[i] + lengths[i + 1] > 2565)
            i += 2
        assert len(bits) % 8 == 0, len(bits)
        out.append(bytes(sum(b << 7 - k for k, b in enumerate(bits[at:at + 8])) for at in range(0, len(bits), 8)))
    return out


def fresh(kind='48', edition=None):
    """Just switched on and loaded, but without the time that takes: it stands at the title."""
    m = Machine(kind, edition, bare=True)
    m.memory[VARS:VARS + 0x600] = [m.sym['begin'] & 1] * 0x600
    m.sim.registers[24] = m.sym['begin']
    m.until('title.key', 3000)
    m.frames(4)
    return m


def save(m):
    """The recorder runs, ENTER, and all that is written."""
    before = m.sim.registers[25]
    m.tap('e', 3, 0)
    m.until('notice', 20000)
    return pulses(m, before)


def play(m, lengths, recorder=3500, wait=.3):
    """`recorder`: the T-states in a millisecond of the machine that has saved"""
    m.ports.tape = Tape([n * m.ms / recorder for n in lengths], m.sim.registers[25] + round(wait * m.ms * 1000))


def rows(m):
    scr = m.screen()
    return [''.join(LETTERS.get(bytes(scr[(r & 24) << 8 | (r & 7) << 5 | c | y << 8] for y in range(8)), '~') for c in range(32)) for r in range(24)]


def sees(m, *names):
    seen = rows(m)
    for name in names:
        text = ''.join(v for what, v in parts(TEXTS[INDEX[name]][2 - SK[m]]) if what == 'text').strip()
        assert any(text in row for row in seen), f'{name} {text!r} is not on the screen:\n' + '\n'.join(seen)


def everything(m):
    """All that belongs to a run, and the walls around the field. `redo` only says that something has to be painted."""
    redo = m.sym['redo']
    return bytes(m.memory[VARS + 51:VARS + 60] + m.memory[VARS + 90:redo] + m.memory[redo + 1:VARS + 240] + m.memory[MAP - 64:MAP + 640])


def table(m):
    lines = [bytes(m.memory[m.sym['table'] + 9 * i:m.sym['table'] + 9 * i + 9]) for i in range(5)]
    return [(''.join(CHARS[c] for c in b[:3]).strip(), int(b[3:6].hex()), b[6] + 1, b[7:9].hex()) for b in lines if any(b[3:6])]


# ---- against the web --------------------------------------------------------------------------

def bcd(*values):
    return int(''.join(f'{v:02x}' for v in values))


def state(m):
    v, w = m.v, m.word

    def plane(name):
        b = m.memory[m.sym[name]:m.sym[name] + 8]
        if not b[0]:
            return 0
        x = b[1] + 256 * b[2]
        x -= 65536 * (x > 32767)
        return [x * 25 + b[3] if b[4] else x * 25 - b[3] + 24, b[4], b[5] + 256 * b[6] - MAP >> 5]
    return dict(phase=v('phase'), runs=v('runs'), at=w('cellp') - MAP, face=v('face'), walks=int(v('walk') > 0), buffer=v('buffer'), lives=v('lives'),
                score=bcd(*(v('score', i) for i in range(3))), bag=[v('bag', i) for i in range(4)], left=w('tsec') * 50 + v('tsub'), mines=w('mines'), combo=w('combo'),
                night=v('night'), cycle=v('cycle'), enemy=plane('enemy'), friend=plane('friend'), near=v('near4'), far=v('far4'),
                dropped=v('ndrop') if v('dropt') else 0,
                stats=[w('esec') * 50 + v('esub'), w('steps'), w('backs'), w('flagged'), w('onmines'), w('deaths'), w('picked'), w('bestc')])


def bare(date, level, start):
    m = Machine(bare=True)
    m.memory[VARS:VARS + 0x600] = [0] * 0x600
    m.poke('lang', m.sym['texts1'] & 255, m.sym['texts1'] >> 8)
    m.call('setupint')
    m.poke('date', *(int(c) for c in date if c != '-'))
    m.poke('daily', 1)
    m.poke('level', level)
    m.call('sow')
    m.poke('told', 9)
    m.poke('playing', 255)
    m.sim.registers[24] = m.sym['enter']
    assert m.go(m.sym['main'], 5000, False)
    m.poke('bag', *(start.get(k, 0) for k in ('red', 'cyan', 'gold', 'green')))
    left = start.get('left', 600_000) // 20
    m.poke('tsec', left // 50 & 255, left // 50 >> 8)
    m.poke('tsub', left % 50)
    return m


def picture(m):
    """The field as it is painted anew."""
    m.call('field')
    return bytes(m.memory[0x4000:0x5000] + m.memory[0x5800:0x5800 + 576])


def moved(m, edition):
    """The run of `m` goes on on another machine. This one is never used again."""
    paused = m.v('runs') == 2
    if not paused:                                          # as `pause` does it, but in this very moment
        m.poke('woken', m.v('runs'))
        m.poke('runs', 2)
    kept, before, white = m.field(), picture(m), m.v('newlit')
    m.sim.registers[24], m.sim.registers[12] = m.sym['main'], 0xFD00
    m.frames(3)
    m.tap('S', 3, 5)
    lengths = save(m)
    n = fresh(edition=edition)
    n.tap('J', 3, 3)
    play(n, lengths)
    n.until('pausepage', 25000)
    n.until('main', 1000)
    n.frames(100)
    assert n.v('runs') == 2 and n.v('newlit') == white and n.field() == kept
    if not paused:
        n.poke('runs', n.v('woken'))
    assert picture(n) == before, 'the field looks different'
    n.poke('redo', 1)
    n.poke('sfxp', 0, 0)
    return n


def game(path, date, level, start='{}'):
    lines, want, moments, chosen = [json.loads(line) for line in open(path)], [0] * 576, {}, random.Random(date)
    m, last, editions = bare(date, int(level), json.loads(start)), -100, itertools.cycle((128, 48))

    def move(name):
        nonlocal m, last
        moments[name] = last = number
        m = moved(m, next(editions))

    for number, line in enumerate(lines):
        w, cells = line.pop('w'), line.pop('cells')
        for k, value in cells:
            want[k] = value
        if m.v('phase') == 0 and number > last + 5:
            now = {'before the first step': m.v('runs') == 0, 'in a pause': m.v('runs') == 2, 'in the middle of a step': m.v('walk') > 4, 'with a step that waits': m.v('buffer'),
                   'the enemy flies': m.v('enemy') and not m.v('fallen'), 'the bombs fall': m.v('enemy') and m.v('fallen') == 1, 'the new mines blink': m.v('dropt'),
                   'a friend flies': m.v('friend'), 'at night': m.v('night'), 'a long chain': m.word('combo') > 9, 'after a mine': m.word('deaths'), 'the enemy is near': m.v('near'),
                   f'frame {number}': number > 50 and chosen.random() < .001}
            for name, yes in now.items():
                if yes and name not in moments:
                    move(name)
                    break
        m.poke('pimm', w.get('dir', 0), 0, 0, 0, w.get('flag', 0), w.get('dirflag', 0), w.get('pause', 0) if m.v('runs') else 0, 0, 0, 0)
        m.poke('said', 0)
        m.call('step', 500)
        if m.v('fallen') == 2 and 'some bombs lie, some do not' not in moments:
            move('some bombs lie, some do not')
        while m.v('fallen') == 2:                           # the web drops all in one frame, here it is one try in each
            m.call('dropone', 500)
        got = state(m)
        for key, value in line.items():
            assert got[key] == value, f'frame {number}: {key} is {got[key]}, not {value}, saved at {moments}\n{w}\n{got}\n{line}'
        assert [c & 0xDF if not c & 16 else c & 128 | 16 for c in m.field()] == want, f'frame {number}: another field, saved at {moments}'
    print(f'{len(lines)} frames as on the web, on {len(moments) + 1} machines one after the other: saved {", ".join(moments)}')


# ---- by hand ----------------------------------------------------------------------------------

def switched_on(kind, language):
    m = Machine(kind)
    m.until('title.key', 5000)
    m.frames(10)
    if language == 'sk':
        m.tap('L', 5, 45)
        SK[m] = 1
    return m


def way(m):
    """The first step towards the exit."""
    field, start, goal = m.field(), m.word('cellp') - MAP, m.v('exit') * 32 + 31
    seen, queue = {start: ''}, [start]
    for at in queue:
        if at == goal:
            return seen[at][0]
        for key, d in ('P', 1), ('A', 32), ('Q', -32), ('O', -1):
            if 0 <= at + d < 576 and not (d == -1 and at % 32 == 0) and at + d not in seen and not field[at + d] & 0x18:
                seen[at + d] = seen[at] + key
                queue.append(at + d)


def first_steps(m, date='20261225'):
    m.tap('_', 5, 25)
    for digit in date:
        m.tap(digit, 4, 6)
    m.tap('e', 5, 20)
    for _ in range(10):                                     # the story
        m.tap('A', 5, 20)
    m.until('main', 20000)
    m.frames(20)
    for _ in range(8):
        m.tap(way(m), 5, 20)
    assert m.v('runs') == 1 and m.v('phase') == 0 and m.word('steps') == 8


def over(m, score, name):
    """The end of a daily run with so many points."""
    m.poke('score', *bytes.fromhex(f'{score:06}'))
    m.tap('H', 5, 20)
    m.tap('X', 5, 0)
    m.until('ending.still', 1000)
    m.frames(60)
    m.tap('A', 5, 30)
    for letter in name:
        m.tap(letter, 5, 8)
    m.tap('e', 5, 30)


def keys(one, other, language='en'):
    m = switched_on(one, language)
    before = md5(m.screen()).digest()
    m.tap('S', 5, 30)                                       # there is nothing to save yet
    assert md5(m.screen()).digest() == before
    first_steps(m)
    m.tap('S', 5, 20)                                       # only in a pause
    m.tap('H', 5, 30)
    sees(m, 'PAUSED', 'LEAF', 'KEEP')
    m.tap('P', 5, 20)
    pause, run = m.screen(), everything(m)
    m.tap('S', 5, 20)
    sees(m, 'SAVE0', 'SAVE1', 'SAVE2')
    m.tap('_', 5, 20)                                       # not now
    assert m.screen() == pause and everything(m) == run
    m.tap('S', 5, 20)
    log = len(m.ports.log)
    lengths = save(m)
    if one == '128':                                        # the chip is told to be silent once and then nothing until the end
        told = m.ports.log[log:]
        off = next(i for i, (_, register, value) in enumerate(told) if (register, value) == (7, 0x3F))
        assert told[off + 1][0] - told[off][0] > 10 * SECOND, 'the music plays into the recording'
    header, data = blocks(lengths)
    assert header == build.header(3, 'MINEFIELD', 804, 0xEA00, 32768) and len(data) == 806 and data == build.tap_block(255, data[1:-1])
    m.frames(20)
    sees(m, 'SAVED', 'SAVE2')
    m.tap('_', 5, 30)
    assert m.screen() == pause and everything(m) == run
    m.tap('H', 5, 1)
    went_on, field = everything(m), m.screen()
    assert went_on != run and m.v('runs') == 1

    n = switched_on(other, language)                        # another machine, or the same one tomorrow
    n.tap('J', 5, 20)
    sees(n, 'LOAD0', 'LOAD1', 'LOAD2')
    play(n, lengths, m.ms)
    n.frames(400)
    sees(n, 'LOADING')
    n.until('pausepage', 15000)
    n.until('main', 1000)
    n.frames(30)
    n.tap('P', 5, 20)
    assert everything(n) == run, [(i, a, b) for i, (a, b) in enumerate(zip(everything(n), run)) if a != b]
    assert n.screen() == pause, 'another pause:\n' + '\n'.join(rows(n))
    n.tap('H', 5, 1)
    n.frames(50)
    m.frames(50)
    assert abs(n.word('tsec') - m.word('tsec')) <= 1 and n.field() == m.field() and n.screen()[:0x1000] == m.screen()[:0x1000]
    assert n.v('playing') == m.v('playing') and (other != '128' or n.v('playing') != 255) or one != other

    over(m, 4711, 'ANN')                                    # and now the tables
    over(n, 815, 'BOB')
    assert [line[:2] for line in table(m)] == [('ANN', 4711)] and [line[:2] for line in table(n)] == [('BOB', 815)]
    m.frames(560)
    sees(m, 'BEST', 'KEEP')
    m.tap('S', 5, 20)
    sees(m, 'SAVE0', 'SAVE1', 'SAVE2')
    lengths = save(m)
    m.frames(5)
    m.tap('_', 5, 40)
    sees(m, 'START', 'OTHER')                               # SPACE was for the message, not for the title
    for again in range(2):
        n.tap('J', 5, 20)
        play(n, lengths, m.ms)
        n.until('notice', 20000)
        n.frames(20)
        sees(n, 'LOADED')
        n.tap('A', 5, 30)
        assert table(n) == [('ANN', 4711, 1, '1225'), ('BOB', 815, 1, '1225')], table(n)
    sees(n, 'START', 'OTHER')
    print(f'{one} to {other}, {language}: a pause of {sum(lengths) / SECOND:.0f} s of tape, the same on both; two tables in one')


# ---- what a tape can do -----------------------------------------------------------------------

def tape():
    m = bare('2026-12-25', 3, {'red': 1})
    m.sim.registers[24], m.sim.registers[12] = m.sym['main'], 0xFD00
    m.poke('runs', 1)
    m.frames(30)
    m.tap('H', 3, 20)
    run = everything(m)
    m.tap('S', 3, 5)
    lengths = save(m)
    good, shuffled = blocks(lengths), random.Random(4)
    long = lambda parts: build.pulses(parts)                                                                    # noqa: E731
    again = lambda body: build.tap_block(body[0], bytes(body[1:-1]))                                            # noqa: E731

    def loads(what, name, n=None, limit=60000):
        if not n:
            n = fresh()
            n.tap('J', 3, 3)
        play(n, what)
        assert n.go(n.sym['pausepage'], limit), f'{name}: nothing was loaded, at {n.near(n.sim.registers[24])}'
        n.until('main', 1000)
        assert everything(n) == run, f'{name}: another run'
        return n

    def refuses(what, name):
        """Says so, changes nothing, and takes the right tape after it."""
        n = fresh()
        n.poke('table', 11, 11, 11, 0, 9, 9, 0, 0x12, 0x24)
        n.tap('J', 3, 3)
        clean = bytes(n.memory[VARS + 90:VARS + 240] + n.memory[MAP - 64:MAP + 640])
        play(n, what)
        assert n.go(n.sym['fetch.bad'], 60000), f'{name}: taken for good'
        n.frames(30)
        sees(n, 'TAPEBAD')
        assert bytes(n.memory[VARS + 90:VARS + 240] + n.memory[MAP - 64:MAP + 640]) == clean and len(table(n)) == 1, f'{name} has left something'
        n.frames(120)
        loads(lengths, f'after {name}', n)

    loads(long(good), 'pulses of the ROM')
    loads([p * 1.07 for p in lengths], 'a slow recorder')
    loads([p * .93 for p in lengths], 'a fast recorder')
    loads([300, *lengths], 'upside down')
    program = build.header(0, 'Minefield', 40, 10, 40), build.tap_block(255, bytes(range(40)))
    other = build.header(3, 'MINEFIELD', 803, 0xEA00, 32768), build.tap_block(255, bytes(803))
    others = [*program, *other, good[1], build.tap_block(0, bytes(3))]
    n = fresh()
    n.tap('J', 3, 3)
    play(n, long(others))
    assert not n.go(n.sym['fetch.bad'], sum(long(others)) / 3500 + 500), 'another file is taken for a damaged save'
    loads(long([*others, *good]), 'behind other files')
    broken = bytearray(good[0])
    broken[5] ^= 4
    loads(long([bytes(broken), good[1], *good]), 'the second copy, for the first one has a bad header')
    for kind in 'a bit', 'two bits that the parity does not see', 'the points by hand', 'a piece is missing', 'the end is missing':
        for _ in range(3):
            body, at, bit = bytearray(good[1]), shuffled.randrange(1, 805), 1 << shuffled.randrange(8)
            if kind == 'the points by hand':
                body[1 + 25 + 5 + shuffled.randrange(3)] ^= bit                                                 # `score`
                body = again(body)
            elif kind == 'a piece is missing':
                del body[at:at + 9]
            elif kind == 'the end is missing':
                del body[at:]
            else:
                body[at] ^= bit
                if kind != 'a bit':
                    body[1 + (at + 77) % 804] ^= bit
            refuses(long([good[0], bytes(body)]), kind)
    where = set()
    for _ in range(40):                                                                                         # SPACE while it loads
        n = fresh()
        n.tap('J', 3, 3)
        play(n, lengths)
        n.frames(shuffled.randrange(600))
        where.add(n.near(n.sim.registers[24]).split('+')[0] if n.sim.registers[24] > 0x7FFF else hex(n.sim.registers[24] & 0xFFF0))
        n.ports.key = '_'
        assert n.go(n.sym['awake'], 1500), 'SPACE does not end it'                                            # the ROM waits a second after the first edge
        n.frames(15)
        assert n.near(n.sim.registers[24]).startswith('awake'), 'SPACE is still down and counts again'
        n.ports.key = ''
        n.frames(60)
        sees(n, 'START', 'OTHER')
    slowest = 0
    for _ in range(25):                                                                                         # and while it saves
        m.sim.registers[24], m.sim.registers[12] = m.sym['main'], 0xFD00
        m.frames(3)
        m.tap('_', 3, 5)
        m.tap('S', 3, 5)
        m.tap('e', 3, 0)
        m.frames(40 + shuffled.randrange(480))
        m.ports.key, since = '_', m.sim.registers[25]
        assert m.go(m.sym['awake'], 9000), 'SPACE does not end it'
        slowest = max(slowest, m.sim.registers[25] - since)
        m.frames(5)
        m.ports.key = ''
        m.frames(20)
        assert m.v('runs') == 2 and everything(m) == run
        sees(m, 'KEEP')
    m.poke('daily', 0)                                                                                          # a random field stays one, and so does the one after it
    m.poke('seed', 1, 2, 3, 4)
    m.tap('S', 3, 5)
    lengths, run, n = save(m), everything(m), None
    n = loads(lengths, 'a random run')
    nexts = []
    for machine in m, n:
        assert machine.v('daily') == 0
        machine.poke('level', 4)
        machine.call('sow')
        nexts.append(machine.field())
    assert nexts[0] == nexts[1] and sum(c & 8 > 0 for c in nexts[0]) > 20, 'the next random field is another one'
    print(f'other files, 15 damaged tapes, SPACE at {len(where)} places while it loads and 25 times while it saves (at most {slowest / SECOND:.1f} s until it is heard)')


if __name__ == '__main__':
    globals()[sys.argv[1]](*sys.argv[2:])
