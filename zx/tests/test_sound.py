#!/usr/bin/env python3
"""What the speaker of a 48K or the AY of a 128K does for every sound of the game, against the sounds that the web game asks its AudioContext for.

The changes of port 0xFE are measured with memory contention and interrupts on: the pitch of every note, when it begins and ends, and that
the rests are rests. Then the sonar, the beacon of the exit and the gem from places around him."""
import json
import subprocess
import sys

from play import HERE, MAP, Machine

web = json.loads(subprocess.run(['node', HERE / 'tests/sounds.mjs', str(HERE / 'build/web.mjs')], capture_output=True, text=True, check=True).stdout)
kind = '128' if '128' in sys.argv else '48'
m = Machine(kind)
m.until('title.key', 5000)
s, FRAME, CLOCK = m.sym, m.frame, 1000 * m.ms
m.poke('quiet', 1)
NEAR = .012 if kind == '48' else .025                       # a 128K is 1.3 % faster, and its chip has only whole periods


def listen(frames):
    """`sync` as the game calls it. For each frame the rising edges of the speaker and how long it is on."""
    out = []
    for _ in range(frames):
        m.ports.speaker.clear()
        m.poke('said', 0)
        m.call('sync', 60, True)
        ups, wide, last = [], [], 0
        if kind == '128':                                   # the chip: pulses of this pitch, and as narrow as they would be that loud
            assert not m.ports.speaker, 'the speaker rattles beside the chip'
            long, loud = 32 * (m.ports.told[0] | m.ports.told[1] << 8), m.ports.told[8]
            out.append(([*range(0, FRAME, long)], [long * 2 ** (loud / 2 - 8.5)] * (FRAME // long)) if loud else ([], []))
            continue
        for t, bit, _ in m.ports.speaker:
            if bit and not last:
                ups.append(t)
            if last and not bit:
                wide.append(t - ups[-1])
            last = bit
        out.append((ups, wide))
    return out


def pitch(frames):
    """Hz of a few frames. Only distances inside a frame count, and not the first one: between two frames the speaker rests a little,
    in the middle of a pulse too."""
    gaps = [b - a for ups, _ in frames for a, b in zip(ups[1:], ups[2:])] or [b - a for ups, _ in frames for a, b in zip(ups, ups[1:])]
    return CLOCK * len(gaps) / sum(gaps) if gaps else 0


def wide(frames):
    """On for this part of the time, 0 to 1."""
    return sum(w for ups, ws in frames for w in ws[:len(ups) - 1]) / max(sum(ups[-1] - ups[0] for ups, _ in frames if len(ups) > 1), 1)


def play(start, frames, **registers):
    m.call('silent', 60, True)
    m.poke('patience', 0, 0)
    m.poke('seen', m.v('ticks'))
    listen(2)
    m.poke('said', 0)
    m.call(start, 200, True, **registers)
    now = m.sim.registers                                   # so that the first frame is a whole one
    now[25] += FRAME - now[25] % FRAME + 40
    m.poke('seen', m.v('ticks'))
    return listen(frames)


checked = 0
for name, want in web.items():
    if not name.startswith('s_') or name.startswith('s_flag'):
        continue
    pattern = name not in ('s_unflag', 's_blocked', 's_pause', 's_resume', 's_clear')
    want = [(f, at, ms - 10 * pattern) for f, at, ms in want]                   # zx-kit lets each note of a pattern fade for 10 ms more
    ends = [(round(at / 20), max(round((at + ms) / 20), round(at / 20) + 1)) for _, at, ms in want]
    heard = play('say', ends[-1][1] + 3, hl=s[name])
    for (freq, _, _), (a, b) in zip(want, ends):
        assert any(ups for ups, _ in heard[a:b]), f'{name}: {freq} Hz in frames {a}-{b} is not heard'
        got = pitch(heard[a:b])
        if freq > 100:
            assert abs(got / freq - 1) < NEAR, f'{name}: {got:.1f} Hz, not {freq}'
        checked += 1
    loud = {f for a, b in ends for f in range(a, b)}
    for f, (ups, _) in enumerate(heard):
        assert f in loud or not ups, f'{name}: frame {f} is not silent'
assert checked == 89, checked

# flags: north is high, south is low, both flat; east rises and west falls around the tone in the middle
for i, (first, second) in enumerate(((560, 560), (440 * 7 / 8, 440 * 9 / 8), (320, 320), (440 * 9 / 8, 440 * 7 / 8))):
    heard = play('say', 8, hl=s[f's_flag{i}'])
    halves = pitch(heard[:2 if first == second else 2]), pitch(heard[-6:-3] if first != second else heard[2:5])
    heard = [f for f in heard if f[0]]
    assert abs(pitch(heard[:2]) / first - 1) < .02 and abs(pitch(heard[-2:]) / second - 1) < .02, (i, pitch(heard[:2]), pitch(heard[-2:]))

# --- what D, E and G make up: he stands in the middle of an empty field
m.poke('daily', 1)
m.poke('runs', 1)


def world(col, row, *cells):
    for i in range(576):
        m.memory[MAP + i] = 0
    at = MAP + row * 32 + col
    m.poke('cellp', at & 255, at >> 8)
    for c, r, kind in cells:
        m.memory[MAP + (row + r) * 32 + col + c] = kind


last = 1
for d in range(1, 6):                                       # the sonar, from near to far
    for c, r in ((d, 0), (-d, 0), (0, d), (0, -d), (d, -d), (-d, d)):
        world(15, 8, (c, r, 8))
        heard = play('sonar', 8)
        assert [bool(ups) for ups, _ in heard] == [True, True] + [False] * 6, (c, r)
        one, two = pitch(heard[:1]), pitch(heard[1:2])
        middle = web[f'sonar{r}'][0][0]
        assert abs((one + two) / 2 / middle - 1) < .04, f'sonar {c},{r}: {one:.0f} {two:.0f}, not around {middle}'
        assert (two > one * 1.15) == (c > 0) and (two < one * .87) == (c < 0), f'sonar {c},{r}: {one:.0f} {two:.0f}'
    now = wide(heard[:2])
    assert now < last, f'sonar: a mine {d} cells away is not quieter than one nearer'
    last = now
world(15, 8, (6, 0, 8), (0, 6, 8))
assert abs(pitch(play('sonar', 6)) / web['s_clear'][0][0] - 1) < NEAR                       # too far away: nothing
for col, c in (1, -2), (30, 2):                             # over the edge in memory there is another row
    world(col, 8, (c, 0, 8), (c, 1, 8), (c, -1, 8))
    assert abs(pitch(play('sonar', 6)) / web['s_clear'][0][0] - 1) < NEAR, f'column {col}: the sonar looks across the edge'
world(15, 8, (3, 0, 8), (-1, 0, 9), (0, 2, 10))
heard = play('sonar', 20)
assert [bool(ups) for ups, _ in heard] == [i % 6 < 2 and i < 18 for i in range(20)]
assert pitch(heard[1:2]) < pitch(heard[:1]) and abs(pitch(heard[6:8]) / web['sonar2'][0][0] - 1) < .02 and pitch(heard[13:14]) > pitch(heard[12:13]), 'the nearest is not the first'
world(15, 8, *((c, r, 8) for c in range(-2, 3) for r in range(-2, 3) if c or r))
assert sum(bool(ups) for ups, _ in play('sonar', 110)) == 32                                # sixteen at most

last = 1
for col in range(0, 29, 4):                                 # the exit: louder the nearer, higher the further up it is
    for row in (0, 5, 8, 17):
        world(col, row)
        m.poke('exit', 8)
        heard = play('wayout', 14)
        want = web[f'exit{8 - row}']
        assert abs(pitch(heard) / want[0][0] - 1) < NEAR, (col, row, pitch(heard), want)
        rests = sum(1 for (a, _), (b, _) in zip(heard, heard[1:]) if a and not b)
        assert rests == len(want), f'exit from {col},{row}: {rests} beeps'
        assert 160 <= 20 * sum(bool(ups) for ups, _ in heard) <= 200
now = []
for col in range(0, 31, 6):
    world(col, 5)
    now.append(wide(play('wayout', 14)))
assert now == sorted(now) and now[-1] > 4 * now[0], now

world(15, 8, (5, 0, 5), (-2, -1, 4))                        # the nearest gem: left and above, so it falls
heard = [f for f in play('nugget', 14) if f[0]]
assert pitch(heard[:3]) > 440 > pitch(heard[-3:]) and len(heard) == 8, (pitch(heard[:3]), pitch(heard[-3:]), len(heard))
world(15, 8)
assert abs(pitch(play('nugget', 6)) / web['s_clear'][0][0] - 1) < NEAR
print(f'{checked} notes of the web have their pitch, their length and their rests; sonar, exit, flags and gem tell where things are')
