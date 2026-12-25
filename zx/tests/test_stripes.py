#!/usr/bin/env python3
"""The loader of tape.asm, from the sound of the TZX to the last byte: every edge must draw the right stripe.

Black and magenta under the tone, cyan and yellow under the data. A damaged tape must end with "R Tape loading error" and
SPACE with "D BREAK", or the player would look at a dead machine. Also at other speeds of the tape and at the 4 MHz of a
Didaktik M."""
import json
import struct
import sys
from itertools import pairwise

import numpy as np
from play import BUILD, EDITIONS, HERE, KINDS, ROM
from skoolkit import CCMIOSimulator, CSimulator

sys.path.insert(0, str(HERE / 'tools'))
from build import pulses  # noqa: E402

SYM = json.loads((BUILD / 'tape-symbols.json').read_text())
CODE = EDITIONS[48].code
PROG = 23755                                                    # where the ROM puts the BASIC program
TONE, DATA = {0, 3}, {5, 6}


def tzx() -> list[bytes]:
    raw, blocks, i = (BUILD / 'minefield48.tzx').read_bytes(), [], 10
    while i < len(raw):
        assert raw[i] == 0x10
        n = struct.unpack('<H', raw[i + 3:i + 5])[0]
        blocks.append(raw[i + 5:i + 5 + n])
        i += 5 + n
    return blocks


class Tape:
    """The EAR socket and the border."""
    def __init__(self, blocks, speed, space):
        self.edges = np.cumsum([1_750_000, *(p * speed for p in pulses(blocks))]).tolist() + [1e15]
        self.at, self.out, self.space, self.border = 0, [], space * 1_000_000, [0]      # the simulator asks for a border

    def read_port(self, registers, port, *_):
        if port & 1:
            return 0xFF
        now = registers[25]
        while self.edges[self.at] <= now:
            self.at += 1
        pressed = self.space and now > self.space and not port & 0x8000
        return 0xBF | (self.at & 1) << 6 & 0xFF if not pressed else 0xBE

    def write_port(self, registers, port, value, *_):
        if not port & 1:
            self.out.append((registers[25], value & 7))


def play(kind='48', speed=1.0, damaged=(), space=0, whole=False) -> str:
    """'' or what is wrong."""
    _, program, *blocks = tzx()
    screen = blocks[0][1:-1]
    for at in damaged:
        blocks[0] = blocks[0][:at] + bytes([blocks[0][at] ^ 4]) + blocks[0][at + 1:]
    frame, interrupt, ms = KINDS[kind]
    memory = [*ROM, *bytes(0xC000)]
    memory[PROG:PROG + len(program) - 2] = program[1:-1]
    tape = Tape(blocks, speed * ms / 3500, space)
    sim = (CSimulator if kind == 'Didaktik M' else CCMIOSimulator)(memory, config={'frame_duration': frame, 'int_active': interrupt})
    sim.set_tracer(tape)
    now = sim.registers
    now[2], now[3] = divmod(PROG + 5, 256)                      # USR leaves its address in BC
    now[10], now[11], now[12], now[24] = 0x5C, 0x3A, 0x7FF0, PROG + 5
    ends = {0x8000: 'the game', 8: 'an error'}
    goal = 0x8000 if whole else SYM['loader.game']
    place, limit = now[24], 170_000 * ms
    if damaged or space:
        goal = 8
    sim.trace(place, goal, 0, round(limit), True, None, None, None, None, None)
    if now[24] != goal:
        return f'stopped at {now[24]:#06x} instead of {ends.get(goal, "the second block")}'
    memory = sim.memory
    if goal == 8:
        code = memory[memory[now[12]] + 256 * memory[now[12] + 1]]
        wanted = 0x0C if space else 0x1A                        # D BREAK - CONT repeats, R Tape loading error
        return '' if code == wanted else f'report {code:#04x}'
    if bytes(memory[0x4000:0x5B00]) != screen or whole and bytes(memory[0x8000:0x8000 + len(CODE)]) != CODE:
        return 'other bytes than on the tape'
    # which stripe belongs to which part of the tape
    start = 1
    for block in blocks[:2 if whole else 1]:
        tone = tape.edges[start - 1], tape.edges[start + 3223 - 1]
        data = tape.edges[start + 3223 + 1], tape.edges[start + 3223 + 1 + 16 * len(block)]
        start += 3223 + 2 + 16 * len(block) + 2
        for name, (begin, end), colours, least in ('tone', tone, TONE, 1000), ('data', data, DATA, 16 * len(block) - 1):
            seen = [colour for t, colour in tape.out if begin + 1000 < t < end]
            if len(seen) < least or set(seen) != colours or any(a == b for a, b in pairwise(seen)):
                return f'{name}: {len(seen)} stripes of {sorted(set(seen))}'
    if {colour for _, colour in tape.out} != TONE | DATA or tape.out[-1][1] and whole:
        return f'other stripes: {sorted({colour for _, colour in tape.out})}, the last is {tape.out[-1][1]}'
    return ''


CASES = {
    'whole tape': {'whole': True}, 'Didaktik M': {'kind': 'Didaktik M'}, '4 % slower': {'speed': 1.04}, '4 % faster': {'speed': 0.96},
    'damaged first byte': {'damaged': (1,)}, 'damaged last byte': {'damaged': (6912,)}, 'damaged parity': {'damaged': (6913,)},
    'block of something else': {'damaged': (0, 6913)}, 'SPACE in the tone': {'space': 6}, 'SPACE in the data': {'space': 40},
}


def main() -> None:
    wrong = {name: result for name, case in CASES.items() if (result := play(**case))}
    print(json.dumps({'cases': len(CASES), 'loader_bytes': SYM['SIZE'], 'wrong': wrong}))
    sys.exit(bool(wrong))


if __name__ == '__main__':
    main()
