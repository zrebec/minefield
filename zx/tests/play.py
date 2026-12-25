#!/usr/bin/env python3
"""A whole ZX Spectrum for the tests: the original ROM, the tape loaded with LOAD "", memory contention, interrupts, keys.

    play.py [48 or 128 or tap]     types LOAD "" and plays the whole tape at the speed of a real one, writes build/loaded48.z80
                                   48 is that edition on a 48K, 128 the other one on a 128K, both hear the TZX with its own
                                   loader; tap is the TAP of the 48K edition for the ROM

Tests of the whole game go on from that snapshot, so what is tested is what the ROM made of the tape, and the only way into
the game is the keyboard. Tests of single routines put the program into the memory themselves: Machine(bare=True)."""
import contextlib
import io
import itertools
import json
import os
import random
import sys
from pathlib import Path

import skoolkit
from skoolkit import CCMIOSimulator, CSimulator, tap2sna
from skoolkit.pagingtracer import SliceableMemory
from skoolkit.snapshot import Snapshot

HERE = Path(__file__).resolve().parents[1]
BUILD = Path(os.environ.get('ZX', HERE)) / 'build'          # test_sabotage.py plays a broken game from another folder
ROM = (Path(skoolkit.__file__).parent / 'resources/48.rom').read_bytes()
# T-states of a frame, length of the interrupt, T-states of a millisecond
KINDS = {'48': (69888, 32, 3500), '128': (70908, 36, 3546.9), 'Didaktik M': (80000, 32, 4000)}
KEYROWS = {0xFE: 'cZXCV', 0xFD: 'ASDFG', 0xFB: 'QWERT', 0xF7: '12345', 0xEF: '09876', 0xDF: 'POIUY', 0xBF: 'eLKJH', 0x7F: '_sMNB'}
SK, EN = 0, 1
MAP, ATTRS, VARS = 0xE100, 0xE400, 0xF000
sys.path.insert(0, str(HERE / 'tools'))


class Edition:
    def __init__(self, number):
        self.sym = json.loads((BUILD / f'minefield{number}.json').read_text())
        self.code = (BUILD / f'minefield{number}.bin').read_bytes()


EDITIONS = {number: Edition(number) for number in (48, 128)}


def load(kind='48', folder=None) -> Path:
    """The ROM reads every pulse of the tape, 2.5 minutes of machine time."""
    place = (folder or BUILD) / f'loaded{kind}.z80'
    machine, tape = ('48', 'tap') if kind == 'tap' else (kind, 'tzx')
    options = [f'machine={machine}', 'fast-load=0', 'accelerator=none', 'cmio=1']
    with contextlib.redirect_stdout(io.StringIO()):
        tap2sna.main([*(x for option in options for x in ('-c', option)), '-s', '32768', str(BUILD / f'minefield{machine}.{tape}'), str(place)])
    return place


class Tape:
    """What comes out of the recorder: pulses in T-states, from the moment `start` on. Before and after them there is only noise."""
    def __init__(self, pulses, start=0):
        self.edges, self.at, self.high = list(itertools.accumulate(pulses, initial=start)), 0, 0

    def ear(self, now):
        while self.at < len(self.edges) and self.edges[self.at] <= now:
            self.at, self.high = self.at + 1, self.high ^ 1
        return self.high if 0 < self.at < len(self.edges) else None


class Ports:
    def __init__(self, chip):
        self.tape, self.mic = None, [(0, 0)]                    # what EAR hears, and when MIC has turned
        self.key, self.since, self.ay, self.log, self.border = '', 0, 0, [], [0]    # keys held, and from when
        self.chip, self.told, self.speaker, self.noise = chip, [0] * 16, [], random.Random(7)

    def read_port(self, registers, port, *_):
        value = 0xFF
        if port == 0xFFFD and self.chip:
            return self.told[self.ay & 15]
        if not port & 1:
            heard = self.tape.ear(registers[25]) if self.tape else None
            value ^= (self.noise.getrandbits(1) if heard is None else heard) << 6       # without a tape nobody knows what EAR hears
            if registers[25] >= self.since:
                for high, keys in KEYROWS.items():
                    if not (port >> 8) & (~high & 0xFF):
                        for bit, key in enumerate(keys):
                            if key in self.key:
                                value &= ~(1 << bit)
        return value

    def write_port(self, registers, port, value, offset=0):
        if port == 0xFFFD:
            self.ay = value
        elif port == 0xBFFD:
            self.told[self.ay & 15] = value
            self.log.append((registers[25], self.ay, value))
        elif not port & 1:
            if value >> 3 & 1 != self.mic[-1][1]:
                self.mic.append((registers[25], value >> 3 & 1))
            self.border.append(value & 7)
            self.speaker.append((registers[25], value >> 4 & 1, value & 7))


class Machine:
    def __init__(self, kind='48', edition=None, bare=False, snapshot=None):
        self.frame, interrupt, self.ms = KINDS[kind]
        self.edition = EDITIONS[edition or (128 if kind == '128' else 48)]
        self.sym = self.edition.sym
        state = None
        if bare:
            ram = [0] * 0x4000 + [*self.edition.code]
            ram += [0x55] * (0xC000 - len(ram))
        else:
            snapshot = snapshot or BUILD / f"loaded{'128' if kind == '128' else '48'}.z80"
            assert 'ZX' in os.environ or snapshot.stat().st_mtime >= (BUILD / 'minefield48.tzx').stat().st_mtime, 'the tape is newer: run play.py'
            state = Snapshot.get(str(snapshot))
            ram = state.ram(-1)
            assert state.pc == 0x8000
            if 'ZX' in os.environ:                       # a broken game was never on a tape
                at = 2 * 0x4000 if len(ram) > 0xC000 else 0x4000
                assert len(ram) <= 0xC000
                ram[at:at + len(self.edition.code)] = self.edition.code
        if len(ram) > 0xC000:
            memory = SliceableMemory(tuple(list(ram[i * 0x4000:(i + 1) * 0x4000]) for i in range(8)), 16)
        else:
            memory = [*ROM, *ram]
        self.ports = Ports(kind == '128')
        simulator = CSimulator if kind == 'Didaktik M' or bare else CCMIOSimulator
        self.sim = simulator(memory, state={'iff': state.iff1 if state else 0, 'im': state.im if state else 1},
                             config={'frame_duration': self.frame, 'int_active': interrupt})
        self.sim.set_tracer(self.ports)
        self.sim.registers[12], self.sim.registers[24] = state.sp if state else 0xFD00, 0x8000
        self.memory = self.sim.memory
        self.random = random.Random(1)

    def go(self, place, ms, interrupts=True):
        """Runs to this address, but not longer than ms. Did it get there?"""
        now = self.sim.registers
        self.sim.trace(now[24], place, 0, now[25] + round(ms * self.ms), interrupts, None, None, None, None, None)
        return now[24] == place

    def call(self, name, ms=60000, interrupts=False, **registers):
        """One routine of the program. Returns the registers."""
        now = self.sim.registers
        order = 'afbcdehl'
        for pair, value in registers.items():
            if pair in ('ix', 'iy'):
                at = 8 if pair == 'ix' else 10
                now[at], now[at + 1] = value >> 8, value & 255
            elif len(pair) == 1:
                now[order.index(pair)] = value
            else:
                now[order.index(pair[0])], now[order.index(pair[1])] = value >> 8, value & 255
        now[12] = 0xFD00 - 2
        self.memory[0xFCFE], self.memory[0xFCFF] = 0x00, 0x5B        # back to 0x5B00
        now[24] = self.sym[name]
        assert self.go(0x5B00, ms, interrupts), f'{name} did not come back in {ms} ms: at {now[24]:#x}, {self.near(now[24])}'
        return now

    def near(self, address):
        if address < 0x8000:
            return hex(address)
        labels = {n: v for n, v in self.sym.items() if 0x8000 <= v <= address}
        best = max(labels, key=labels.get)
        return f'{best}+{address - labels[best]}'

    def until(self, name, ms=3000):
        assert self.go(self.sym[name], ms), f'{name} was not reached in {ms} ms, but {self.near(self.sim.registers[24])}'

    def frames(self, n):
        self.go(0x10000, n * self.frame / self.ms)

    def tap(self, key, down=3, up=4):
        """A finger: so many frames down, then up."""
        self.ports.key = key
        self.frames(down)
        self.ports.key = ''
        self.frames(up)

    def v(self, name, offset=0):
        return self.memory[self.sym[name] + offset]

    def word(self, name, offset=0):
        return self.v(name, offset) + 256 * self.v(name, offset + 1)

    def poke(self, name, *values):
        for i, value in enumerate(values):
            self.memory[self.sym[name] + i] = value & 255

    def field(self):
        return [self.memory[MAP + i] for i in range(576)]

    def screen(self):
        return bytes(self.memory[0x4000:0x5B00])


def photo(screen: bytes, place, scale=2, flash=False) -> None:
    from PIL import Image
    palette = [tuple((255 if bright else 215) * (i >> bit & 1) for bit in (1, 2, 0)) for bright in (0, 1) for i in range(8)]
    image = Image.new('RGB', (256, 192))
    px = image.load()
    for y in range(192):
        for col in range(32):
            byte = screen[(y & 0xC0) << 5 | (y & 7) << 8 | (y & 0x38) << 2 | col]
            attr = screen[0x1800 + (y >> 3) * 32 + col]
            bright = attr >> 3 & 8
            for bit in range(8):
                on = (byte >> (7 - bit) & 1) ^ (flash and attr >> 7)
                px[col * 8 + bit, y] = palette[(attr & 7 if on else attr >> 3 & 7) + bright]
    image.resize((256 * scale, 192 * scale), Image.NEAREST).save(place)


if __name__ == '__main__':
    for machine_kind in sys.argv[1:] or ['48']:
        print(load(machine_kind))
