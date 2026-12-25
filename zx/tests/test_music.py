#!/usr/bin/env python3
"""The music: every frame of every tune, as the program tells it to the chip, against the second player in tools/music.py.

    test_music.py chip         the 128K edition: whole tunes and the beginning of the second time round, and M, and how the music
                               steps back under an effect
    test_music.py small        the same for the two tunes of the 48K edition, when it finds a chip
    test_music.py <tune>       a tune of the 48K edition on a 48K: the speaker plays its two voices in tune"""
import json
import sys
from itertools import pairwise

from play import BUILD, Machine
from music import Player, Score, period

SMALL = 'title', 'won'


def told(m) -> list[int]:
    m.call('isr')
    return m.ports.told[:11]


def chip(edition: int, score: Score) -> str:
    frames = 0
    for number, name in enumerate(score.tunes):
        m = Machine('128', edition, bare=True)
        m.memory[0xF000:0xF600] = [0] * 0x600
        m.call('setupint')
        assert m.v('speaker') == 0, 'the chip is there'
        m.call('play', a=number)
        player, most = Player(score, name), round(score.seconds(name) * 50) + 300
        player.hiss, log = 0, []
        for i in range(most):
            wanted, heard = player.step(), told(m)
            assert heard == wanted, f'{name}, frame {i} (row {i // player.speed}): {heard} instead of {wanted}'
            log.append(wanted)
        frames += most
        if name == 'title' and edition == 128:
            (BUILD / 'title.json').write_text(json.dumps(log))              # for test_page.mjs
    for name, voice, step, wide, tone, loud in ('ewidth', 0, 'estep', 128, 440, 15), ('dwidth', 2, 'dstep', 32, 1300, 12):
        m.poke(step, *divmod(round(tone * 65536 * 128 / 3_500_000), 256)[::-1])
        m.poke(name, wide)                                  # an effect or a plane takes one voice, the others are four steps softer
        for _ in range(100):
            wanted, got = player.step(), told(m)
            wanted[8:] = [max(v - 4, 0) for v in wanted[8:]]
            wanted[8 + voice] = loud
            assert abs((got[2 * voice] | got[2 * voice + 1] << 8) * 16 * tone / 1_750_000 - 1) < .006, f'{name}: not {tone} Hz'
            wanted[2 * voice:2 * voice + 2] = got[2 * voice:2 * voice + 2]
            if not voice:
                wanted[7] = 0x38
            assert got == wanted, f'{name}: {got}, not {wanted}'
        m.poke(name, 0)
    m.call('hush')
    assert all(told(m)[8:] == [0, 0, 0] for _ in range(50)), 'M does not silence it'
    m.call('hush')
    assert all(told(m) == player.step() for _ in range(50)), 'it does not go on from the same place'
    return f'{len(score.tunes)} tunes, {frames} frames are the same'


def heard(entries: list, first: int) -> tuple[float, float]:
    """One of the two tones: T-states of its period and its width, counted in entries, 144 T from one to the next."""
    bits = [bit for _, bit in entries[first::2]]
    ends = [i for i, (a, b) in enumerate(zip(bits, bits[1:]), 1) if a > b]      # a louder tone begins sooner, but it ends when it always did
    most = max((b - a for a, b in pairwise(ends)), default=0)
    ends = [a for a, b in zip(ends, [*ends[1:], 1 << 30]) if b - a > most / 2]    # a tone that gets softer just as it begins, begins again
    if len(ends) < 2:
        return 0, sum(bits) / max(len(bits), 1)
    return 144 * (ends[-1] - ends[0]) / (len(ends) - 1), sum(bits[ends[0]:ends[-1]]) / (ends[-1] - ends[0])


def speaker(name: str, passes: int) -> str:
    """One pass of 21 ms for each frame of the player."""
    score = Score(only=SMALL)
    m = Machine('48')
    m.poke('songs', list(score.tunes).index(name))          # the title is the one place where a tune is heard for long
    m.until('tune.pass', 20000)
    marks = []
    for _ in range(passes + 2):
        marks.append((m.sim.registers[25], len(m.ports.speaker)))
        m.until('tune.pass')
    player = Player(score, name)
    parts: list[list] = [[], []]                            # note, first pass, volumes
    for i in range(1, passes + 1):
        player.step()
        for k, voice in enumerate(player.voices[1:]):
            if voice.struck and player.tick == player.speed or i == 1:
                parts[k].append([voice.note, i, []])
            parts[k][-1][2].append(voice.volume)
    notes = 0
    for k, which in enumerate(('the tune', 'the bass')):
        for note, first, volumes in parts[k][:-1]:
            entries = [(t, bit) for t, bit, _ in m.ports.speaker[marks[first][1]:marks[first + len(volumes)][1]]]
            length, on = heard(entries, 1 - k)
            where = f'{name}, {which}, frames {first} to {first + len(volumes) - 1}'
            assert len(entries) == 1024 * len(volumes), f'{where}: {len(entries)} entries'
            if note is None:
                assert not any(bit for _, bit in entries[1 - k::2]), f'{where}: it does not rest'
                continue
            wanted = 32 * period(note) * 72 / 64
            assert abs(length / wanted - 1) < .02, f'{where}: its pitch {length / wanted:.3f}'
            assert abs(on - sum(volumes) / len(volumes) / 32) < .06, f'{where}: its width {on:.2f}'
            notes += 1
    long = sorted((b - a) / m.frame for (a, _), (b, _) in pairwise(marks[1:]))
    assert 1.04 < long[0] and long[-1] < 1.14, f'one pass for a frame: {long[0]:.2f} to {long[-1]:.2f} of it'
    assert notes > 40, notes
    return f'{name}: {notes} notes of the speaker are in tune'


what = sys.argv[1]
print(chip(128, Score()) if what == 'chip' else chip(48, Score(only=SMALL)) if what == 'small' else speaker(what, 1500))
