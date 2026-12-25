#!/usr/bin/env python3
"""Two things at once: a mine at the edge of the field, a key in the very frame in which something else happens, night while a warning
sounds. Everything that an independent check of the game found is here, so that it does not come back.

    test_details.py [48 or 128] [part of a name]"""
import sys
from itertools import groupby

from play import MAP, Machine

kind = next((a for a in sys.argv[1:] if a in ('48', '128')), '48')
only = next((a for a in sys.argv[1:] if a not in ('48', '128')), '')
ATTR = 0x5800
KEY = {'P': (1, 0), 'O': (-1, 0), 'A': (0, 1), 'Q': (0, -1)}


def level(number, daily=1, date='20261225', bag=(0, 0, 0, 0), music=False):
    """The first frame of a level, on a machine without a ROM tape."""
    m = Machine(kind, bare=True)
    m.memory[0xF000:0xF600] = [0] * 0x600
    texts = m.sym['texts1']
    m.poke('lang', texts & 255, texts >> 8)
    m.call('setupint')
    m.poke('speaker', 0 if kind == '128' else 1)
    m.poke('quiet', 0 if music else 1)
    m.poke('date', *map(int, date))
    m.poke('daily', daily)
    m.poke('level', number)
    m.call('sow')
    m.poke('told', 9)
    m.poke('playing', 255)
    m.poke('bag', *bag)
    m.sim.registers[24] = m.sym['enter']
    m.until('main', 5000)
    m.frames(3)
    return m


def stand(m, col, row, runs=1):
    """He stands there and looks around as if he had come on foot."""
    at = MAP + row * 32 + col
    m.poke('cellp', at & 255, at >> 8)
    m.poke('runs', runs)
    m.memory[at] &= 0xE0
    m.call('around')
    m.sim.registers[24] = m.sym['main']
    m.poke('redo', 1)


def put(m, col, row, what):
    m.memory[MAP + row * 32 + col] = what


def fresh(m):
    """What differs from a screen painted anew: the colours of the field and all below it."""
    m.poke('lit', 0) if m.v('lit') else None
    m.frames(3)
    now = list(m.memory[ATTR:ATTR + 768])
    m.call('field')
    m.poke('redo', 1)
    m.call('draw')
    m.poke('dirty', 0xFF)
    m.call('hudall')
    new = m.memory[ATTR:ATTR + 768]
    return [(i % 32, i // 32, hex(a), hex(b)) for i, (a, b) in enumerate(zip(now, new)) if a != b]


def pulses(m):
    """When the speaker goes on in the next frame."""
    last = m.ports.speaker[-1][1] if m.ports.speaker else 0
    m.ports.speaker.clear()
    m.frames(1)
    ups = []
    for t, bit, _ in m.ports.speaker:
        if bit and not last:
            ups.append(t)
        last = bit
    return ups


def tone(m, voice=0):
    """Hz of what this voice of the chip does without the music, 0 = nothing."""
    low, high = m.ports.told[2 * voice:2 * voice + 2]
    return 1773450 / 16 / (high << 8 | low) if m.ports.told[8 + voice] else 0


def heard(m, frames):
    """For each frame: how often the speaker goes on, or with the chip 2 for an effect."""
    out = []
    for _ in range(frames):
        ups = pulses(m)
        assert kind == '48' or not ups, 'the speaker rattles beside the chip'
        out.append(len(ups) if kind == '48' else 2 * (tone(m) > 0))
    return out


def groups(ups):
    """Beeps: (first frame, how many frames) of whatever sounds without a rest."""
    out = []
    for i, n in enumerate(ups):
        if n > 1:
            if out and out[-1][0] + out[-1][1] == i:
                out[-1][1] += 1
            else:
                out.append([i, 1])
    return out


def alike(one, other):
    """The same beeps. The last pulses of one may fall into the next frame."""
    return len(one) == len(other) and all(abs(a - b) < 2 for (_, a), (_, b) in zip(one, other))


def empty(m):
    """Nothing lies in the field but the fence."""
    for i in range(576):
        if not m.memory[MAP + i] & 16:
            m.memory[MAP + i] = 0


def edge_clusters():
    for row in 0, 17:
        m = level(1)
        empty(m)
        put(m, 24, row, 9)
        m.call('field')
        stand(m, 23, row)
        bag = list(m.memory[ATTR + 18 * 32:ATTR + 768])
        m.tap('P', 3, 60)
        assert m.v('deaths') == 1 and not m.v('phase')
        assert not (wrong := fresh(m)), (row, wrong)
        assert bag[:32] == list(m.memory[ATTR + 18 * 32:ATTR + 19 * 32])


def plane_and_mine():
    for moment in range(40, 150, 7):
        m = level(1)
        empty(m)
        put(m, 4, 9, 8)
        m.call('field')
        stand(m, 3, 9)
        m.poke('wait', 1, 0)
        m.frames(moment)
        m.tap('P', 3, 200)
        assert m.v('deaths') == 1 and not m.v('enemy')
        assert not (wrong := fresh(m)), (moment, wrong)


def no_score():
    for key in 'OQP':
        m = level(0, daily=0)
        m.tap(key, 3, 30)
        assert m.v('runs') == 1
        assert not any(a & 128 for a in m.memory[ATTR + 21 * 32:ATTR + 22 * 32]), f'it blinks after {key}'


def pause_and_mine():
    kinds, ends = set(), set()
    for offset in range(16):
        for goal in 'mine', 'exit':
            m = level(0)
            empty(m)
            if goal == 'mine':
                put(m, 10, 9, 8)
                stand(m, 9, 9)
            else:
                stand(m, 31, m.v('exit'))
            m.ports.key = 'P'
            m.frames(3)
            m.ports.key = ''
            m.frames(offset)
            m.ports.key = 'H'
            m.frames(3)
            m.ports.key = ''
            if goal == 'exit' and m.go(m.sym['finished.tones'], 1000):
                ends.add(bytes(m.memory[0x4000:0x5000]) + bytes(m.memory[ATTR:ATTR + 576]))     # over the field, not over the help
                kinds.add(goal)
                continue
            m.frames(60)
            assert m.v('runs') == 2 and m.v('phase') == 0, (goal, offset, m.v('runs'), m.v('phase'))
            page = bytes(m.memory[ATTR:ATTR + 576])
            kinds.add((goal, m.v('deaths')))
            assert not {0x04, 0x44} & set(page), f'{goal} {offset}: the field shines through the help'
    assert kinds >= {'exit', ('mine', 0), ('mine', 1)} and len(ends) == 1, (kinds, len(ends))


def last_moment():
    ends = set()
    for tsub in range(4, 24):
        m = level(0)
        empty(m)
        put(m, 10, 9, 8)
        stand(m, 9, 9)
        m.poke('tsec', 0, 0)
        m.poke('tsub', tsub)
        m.ports.key = 'P'
        for _ in range(60):
            m.frames(1)
            assert m.word('tsec') < 600, f'{m.word("tsec")} seconds are left'
            if m.v('phase') == 3:
                break
        assert m.v('phase') == 3
        ends.add(m.v('deaths'))
    assert ends == {0, 1}, ends


def shown_at_dusk():
    m = level(0, daily=0)
    put(m, 2, m.v('start'), 0)
    stand(m, 1, m.v('start'))
    m.poke('cycle', 1)
    m.ports.key = 'P'
    m.frames(4)
    m.ports.key = 'D'
    m.frames(4)
    m.ports.key = ''
    m.frames(20)
    mines = [i for i in range(576) if m.memory[MAP + i] & 8]
    assert m.v('peek') == 1 and m.v('night') == 1 and all(m.memory[ATTR + i] & 7 == 2 for i in mines), 'the night hides what D shows'


def warning_at_dusk():
    for mines, beeps in ((1, 1), (3, 3)):
        alone = None
        for cycle in 5, 1:                                  # an ordinary step, and the one at which night falls
            m = level(1)
            empty(m)
            for c, r in ((11, 9), (10, 8), (10, 10))[:mines]:
                put(m, c, r, 8)
            m.call('field')
            stand(m, 9, 9)
            m.poke('cycle', cycle)
            m.frames(20)
            m.ports.key = 'P'
            m.frames(3)
            m.ports.key = ''
            got = groups(heard(m, 60))
            assert m.v('night') == (cycle == 1) and m.v('nearby') == mines
            assert len(got) == beeps, f'{mines} mines, cycle {cycle}: {got}'
            alone = alone or got
            assert sum(n for _, n in got) >= sum(n for _, n in alone), (alone, got)


def without_music():
    for place, least in (('finished', 25), ('over', 60), ('won', 25)):
        m = level(0)
        m.poke('phase', 2)
        m.sim.registers[24] = m.sym[place]
        ups = heard(m, 110)
        assert sum(n > 1 for n in ups) >= least, f'{place}: {sum(n > 1 for n in ups)} frames are heard'


def count_first():
    """He presses a key while the beeps of a warning are still to be counted."""
    def walk(key, wait=6):
        m = level(1)
        empty(m)
        for c, r in (11, 9), (10, 8), (10, 10):
            put(m, c, r, 8)
        m.call('field')
        stand(m, 9, 9)
        m.frames(20)
        m.ports.key = 'P'
        m.frames(3)
        m.ports.key = ''
        while m.v('walk') or not m.v('nearby'):
            m.frames(1)
        ups = heard(m, wait)
        for one in key:
            m.ports.key = one
            ups += heard(m, 2)
            m.ports.key = ''
            ups += heard(m, 1)
        return groups(ups + heard(m, 90))

    plain = walk('')
    assert len(plain) == 3, plain
    answers = {}
    for key in 'EGDFH':
        got = walk(key)
        assert [n for _, n in got[:2]] == [n for _, n in plain[:2]] and len(got) > 3 or len(got) == 3 and got[2][1] > plain[2][1], f'{key}: {got}, alone {plain}'
        answers[key] = got[2:]
    assert alike(walk('ED')[2:], answers['D']), ('E and then D', walk('ED')[2:], answers['D'])
    assert alike(walk('DE')[2:], answers['E']), ('D and then E', walk('DE')[2:], answers['E'])


def clean_planes():
    """A plane does not rattle: on the chip it is one tone without an end, on the speaker beats without a hole, two tones in turn. An
    effect has the speaker for itself, and on the chip the plane steps back."""
    m = level(2)
    empty(m)
    stand(m, 16, 9)
    m.poke('wait', 1, 0)
    m.frames(20)
    assert m.v('enemy') == 1
    m.poke('dage', 200)                                     # a slow plane: the count of its frames begins again
    m.frames(2)
    m.until('isr')
    if kind == '128':
        tones = [round(tone(m, 2)) for _ in range(100) if not pulses(m)]
        loud = m.ports.told[10]
        assert len(tones) == 100 and {*tones} == {1403, 1232} and loud == 14, (tones, loud)
        long = [len([*g]) for _, g in groupby(tones)][1:-1]
        assert {*long} == {2} and len(long) > 45, f'it does not sway twelve times a second: {long}'
        m.tap('D', 2, 1)
        assert tone(m) and tone(m, 2) > 1200 and m.ports.told[10] == loud - 4, 'the plane is as loud as the answer'
        return
    beats, last = [], -5
    for i in range(100):
        start = m.sim.registers[25]
        ups = pulses(m)
        if len(ups) < 5:
            assert not ups or len(ups) == 1 and ups[0] - start < 2000, f'frame {i}: {len(ups)} pulses are no tone'     # the last one, behind the interrupt
            continue
        apart = [b - a for a, b in zip(ups, ups[1:])]
        assert max(apart) - min(apart) < 300, f'frame {i}: a hole in the beat, {sorted(apart)}'
        assert i - last == 5 or last < 0, f'beats in frames {last} and {i}'
        last = i
        beats.append(round(3_500_000 * len(apart) / sum(apart), -2))
    assert len(beats) == 20 and {*beats[::2]} != {*beats[1::2]} and {*beats} == {1200, 1400}, beats
    for c in 14, 13, 12, 11, 18:
        put(m, c, 9, 8)
    m.ports.key = 'D'                                       # five pings, two frames each, and four of silence behind each
    m.frames(2)
    m.ports.key = ''
    assert sum(len(pulses(m)) > 4 for _ in range(28)) in (9, 10), 'the plane sounds between the pings'


def gem_and_mine():
    m = level(1, bag=(1, 0, 0, 0))
    empty(m)
    put(m, 10, 9, 4)                                        # the second red gem: a life, and beside it a mine
    put(m, 11, 9, 8)
    m.call('field')
    stand(m, 9, 9)
    lives = m.v('lives')
    m.frames(20)
    m.ports.key = 'P'
    m.frames(3)
    m.ports.key = ''
    tones = []
    for _ in range(40):
        ups = pulses(m)
        tones += [3_500_000 / (b - a) for a, b in zip(ups, ups[1:])] if kind == '48' else 3 * [tone(m)]
    order = [name for f in tones for name, hz in (('chime', 880), ('warning', 250), ('life', 392)) if abs(f / hz - 1) < .02]
    assert m.v('lives') == lives + 1
    runs = [n for n, group in groupby(order) if len([*group]) > 1]
    assert [n for n, _ in groupby(runs)] == ['chime', 'warning', 'life'], order


def answers_to_d():
    m = level(1)
    empty(m)
    put(m, 12, 9, 8)
    stand(m, 10, 9)
    m.frames(20)
    m.tap('D', 2, 40)
    m.tap('E', 2, 4)
    m.tap('D', 2, 1)
    assert m.v('swept') == 1, 'D is not heard after E'
    place = m.word('sfxp')
    m.tap('D', 2, 1)
    assert m.word('sfxp') >= place, 'the second D starts the first one again'


def music_key():
    for wait in 2, 20, 60, 110:
        m = level(0, music=True)
        m.poke('phase', 2)
        m.sim.registers[24] = m.sym['finished']
        m.frames(wait)
        m.tap('M', 3, 3)
        m.until('main', 20000)
        assert m.v('quiet') == 1, f'M {wait} frames after the end of the level'
    m = level(0, music=True)
    m.sim.registers[24] = m.sym['over']
    m.frames(8)
    m.tap('M', 3, 40)
    assert m.v('quiet') == 1, 'M at the start of the end'


def leaving_early():
    for daily, points, runs, place in ((1, 0x20, 1, 'over'), (1, 0, 0, 'title'), (0, 0x20, 1, 'title')):
        m = level(0, daily=daily)
        stand(m, 5, 9, runs)
        m.poke('score', 0, points, 0)
        m.tap('H', 3, 10)
        assert m.v('runs') == 2
        m.ports.key = 'X'
        m.until(place, 400)


def first_seeds():
    """R on the title of a machine just loaded, while the speaker or the chip plays."""
    m = Machine(kind)
    m.until('title.key', 5000)
    keep, seeds = m.sim.registers, set()
    for _ in range(40):
        m.frames(3)
        now, stack, seed = list(keep), m.memory[0xFC00:0xFE00], (m.v('seed'), m.v('seed', 1))
        keep[24], keep[15] = m.sym['anyday'], 0             # R alone does not make up for it: here it is the same every time
        assert m.go(m.sym['random'], 50, False)
        seeds.add((m.v('seed'), m.v('seed', 1)))
        for i, value in enumerate(now):
            keep[i] = value
        m.memory[0xFC00:0xFE00] = stack
        m.poke('seed', *seed)
    assert len(seeds) > 36, f'40 keys at different moments make {len(seeds)} seeds'


done = []
for name, test in list(globals().items()):
    if callable(test) and getattr(test, '__module__', '') == '__main__' and test.__code__.co_argcount == 0 and only in name:
        test()
        done.append(name)
assert done
print(f'{kind}: {len(done)} things at once: {", ".join(n.replace("_", " ") for n in done)}')
