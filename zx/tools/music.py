#!/usr/bin/env python3
"""music.txt to the bytes of the player in game.asm, and the same player once more in Python.

    music.py                     prints the size of everything
    music.py listen <folder>     a WAV of every tune, as the chip of a 128K would play it

The second player is what tests/test_music.py holds against the first one, frame by frame.

A pattern: bits 7-2 of a byte are the note (0 = B1, 61 a rest, 62 the last note goes on), bits 1-0 how many rows, 0 = as many as the
last LENGTH said. Bits 7-2 = 63: 0 the end, 1 INSTRUMENT and its number, 2 LENGTH and the rows.
An order: below 0x80 a pattern, 0x80-0xFE semitones + 0xBF for what follows, 0xFF back to the address after it.
An instrument: when it starts to sway (0 = never, 128 = never, and it is not moved with the pattern), then frames. Bits 3-0 volume, 4 no tone, 5 noise, 6 semitones; noise and semitones
come as further bytes. Bit 7 = so many bytes back.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
CLOCK = 1_773_400
STEPS = {'c': 0, 'd': 2, 'e': 4, 'f': 5, 'g': 7, 'a': 9, 'b': 11}
LOWEST = 1 * 12 + 11                                    # B1, note number 0
REST, HOLD, COMMAND = 61, 62, 63
SHIFT = 0xBF
FIXED = 128
ROWS = 12
PERIODS = [round(CLOCK / 16 / (440 * 2 ** ((LOWEST - 12 + i - 57) / 12))) for i in range(12)]  # an octave below it, where the drum falls to
SWAY = [0, 1, 2, 1, 0, -1, -2, -1]


def pitch(name: str) -> int:
    letter, sign, octave = re.fullmatch(r'([a-g])([#b]?)(\d)', name).groups()
    return int(octave) * 12 + STEPS[letter] + {'': 0, '#': 1, 'b': -1}[sign] - LOWEST


def instrument(text: str) -> list[int]:
    words = text.split()
    sway = int(words.pop(0)[3:]) if words[0].startswith('vib') else FIXED if words[0] == 'fixed' else 0
    del words[:sway == FIXED]
    out, back = [sway], None
    for word in words:
        if word.startswith('['):
            back = len(out)
        volume, noise, dumb, steps = re.fullmatch(r'(\d+)(?:n(\d+))?(x?)([+-]\d+)?', word.strip('[]')).groups()
        assert 0 <= int(volume) <= 15
        out.append(int(volume) | 16 * bool(dumb) | 32 * bool(noise) | 64 * bool(steps))
        out += [int(value) & 255 for value in (noise, steps) if value]
    assert back, text
    return out + [128 | len(out) - back]


class Score:
    def __init__(self, path: Path = HERE / 'music.txt', only: tuple[str, ...] | None = None) -> None:
        self.instruments: dict[str, list[int]] = {}
        self.patterns: dict[str, list[int]] = {}
        self.rows: dict[str, int] = {}
        self.tunes: dict[str, tuple[int, dict[str, list[int]]]] = {}
        part, texts, tune = '', {}, ''
        for line in path.read_text().splitlines():
            line = re.sub(r'(^|\s)# .*|^#.*', '', line).rstrip()
            if not line:
                continue
            if line.startswith('@'):
                part = line[1:]
            elif part == 'instruments':
                name, _, text = line.partition(' ')
                self.instruments[name] = instrument(text)
            elif part == 'patterns':
                if line[0] == ' ':
                    texts[name] += line
                else:
                    name, _, texts[name] = line.partition(' ')
            elif ':' in line:
                voice, _, order = line.partition(':')
                self.tunes[tune][1][voice.strip()] = order.split()
            else:
                tune, speed = line.split()
                self.tunes[tune] = int(speed), {}
        self.names = list(self.instruments)
        for name, text in texts.items():
            self.patterns[name] = self.pattern(name, text)
        if only:                                        # the 48K edition takes along only what it plays
            self.tunes = {name: tune for name, tune in self.tunes.items() if name in only}
            played = {word for _, voices in self.tunes.values() for order in voices.values() for _, word in self.order(order)}
            self.patterns = {name: code for name, code in self.patterns.items() if name in played}
        self.places = list(self.patterns)
        self.check()

    def pattern(self, name: str, text: str) -> list[int]:
        out, length, rows, playing = [], 0, 0, None
        for bar in text.split('|'):
            start = rows
            for word in bar.split():
                if word[0] == '=':
                    if playing != word:
                        out += [COMMAND << 2 | 1, self.names.index(word[1:])]
                    playing = word
                    continue
                note, many = word.split('*')
                many = int(many)
                if many > 3 and many != length:
                    out += [COMMAND << 2 | 2, many]
                    length = many
                value = {'-': REST, '~': HOLD}.get(note)
                if value is None:
                    value = pitch(note)
                    assert 0 <= value < REST, f'{name}: {note}'
                out.append(value << 2 | (many if many < 4 else 0))
                rows += many
            assert rows - start == ROWS, f'{name}: a bar of {rows - start} rows: {bar}'
        self.rows[name] = rows
        return out + [COMMAND << 2]

    def order(self, words: list[str]) -> list[tuple[int, str]]:
        """(semitones, pattern) one by one."""
        out = []
        for word in words:
            name, shifts, many = re.fullmatch(r'([A-Za-z]+\d?)((?:[+-]\d+)*)(?:\*(\d+))?', word).groups()
            assert name in self.patterns, word
            out += [(sum(map(int, re.findall(r'[+-]\d+', shifts))), name)] * int(many or 1)
        return out

    def check(self) -> None:
        for tune, (_, voices) in self.tunes.items():
            long = {v: sum(self.rows[p] for _, p in self.order(o)) for v, o in voices.items()}
            assert set(voices) == set('ABC') and len(set(long.values())) == 1, f'{tune}: {long}'
            for _, name in self.order(voices['B'] + voices['C']):
                code = self.patterns[name]
                assert code[0] == COMMAND << 2 | 1 or name.startswith('rest'), f'{name} has no instrument'
                used = [self.instruments[self.names[n]] for c, n in zip(code, code[1:]) if c == COMMAND << 2 | 1]
                assert not any(self.noisy(data) for data in used), f'{name}: only voice A may have noise'

    @staticmethod
    def noisy(data: list[int]) -> bool:
        at, found = 1, False
        while not data[at] & 128:
            found |= bool(data[at] & 48)
            at += 1 + (data[at] >> 5 & 1) + (data[at] >> 6 & 1)
        return found

    def encoded(self, words: list[str]) -> list[int]:
        out, shift = [], 0
        for steps, name in self.order(words):
            if steps != shift:
                out.append(SHIFT + steps)
                shift = steps
            out.append(self.places.index(name))
        if shift:                                       # the loop starts as the tune did
            out.append(SHIFT)
        return out

    def seconds(self, tune: str) -> float:
        speed, voices = self.tunes[tune]
        return sum(self.rows[p] for _, p in self.order(voices['A'])) * speed / 50

    def assembler(self) -> list[str]:
        db = lambda data: '        db ' + ','.join(map(str, data))                                              # noqa: E731
        out = [f'REST equ {REST}', f'HOLD equ {HOLD}', f'COMMAND equ {COMMAND}', f'PLAIN equ {SHIFT}']
        out += ['periods:', '        dw ' + ','.join(map(str, PERIODS))]
        out += ['tunes:'] + [f'        dw tune_{name}' for name in self.tunes]
        out += [f'TUNE_{name.upper()} equ {i}' for i, name in enumerate(self.tunes)]
        for name, (speed, voices) in self.tunes.items():
            out += [f'tune_{name}:', db([speed]), '        dw ' + ','.join(f'order_{name}_{v}' for v in 'ABC')]
            for v in 'ABC':
                out += [f'order_{name}_{v}:', db(self.encoded(voices[v]) + [255]), f'        dw order_{name}_{v}']
        out += ['patterns:'] + [f'        dw pattern{i}' for i in range(len(self.places))]
        for i, name in enumerate(self.places):
            out += [f'pattern{i}:', db(self.patterns[name])]
        out += ['instruments:'] + [f'        dw instrument{i}' for i in range(len(self.names))]
        for i, name in enumerate(self.names):
            out += [f'instrument{i}:', db(self.instruments[name])]
        return out


class Voice:
    def __init__(self, score: Score, order: list[int]) -> None:
        self.score, self.order, self.at, self.shift = score, order, 0, 0
        self.stream, self.read, self.wait, self.length = [COMMAND << 2], 0, 1, 0
        self.instrument, self.frame, self.note, self.age = [0, 0, 129], 1, 0, 0
        self.volume, self.period, self.tone, self.noise = 0, 0, True, None
        self.struck = False                             # a note or a rest has begun in this row

    def row(self) -> None:
        self.struck = False
        self.wait -= 1
        if self.wait:
            return
        while True:
            byte = self.stream[self.read]
            self.read += 1
            value, rows = byte >> 2, byte & 3
            if value == COMMAND:
                if rows == 0:
                    while True:
                        if self.at == len(self.order):
                            self.at = 0
                        entry = self.order[self.at]
                        self.at += 1
                        if entry < 128:
                            break
                        self.shift = entry - SHIFT
                    self.stream, self.read = self.score.patterns[self.score.places[entry]], 0
                elif rows == 1:
                    self.instrument = self.score.instruments[self.score.names[self.stream[self.read]]]
                    self.read += 1
                else:
                    self.length = self.stream[self.read]
                    self.read += 1
                continue
            self.wait = rows or self.length
            if value != HOLD:
                self.struck, self.age, self.frame = True, 0, 1
                self.note = None if value == REST else value + self.shift * (self.instrument[0] != FIXED)
            return

    def sound(self) -> None:
        if self.note is None:
            self.volume, self.tone, self.noise = 0, True, None
            return
        data = self.instrument
        if data[self.frame] & 128:
            self.frame -= data[self.frame] & 127
        byte = data[self.frame]
        self.frame += 1
        self.volume, self.tone, self.noise, steps = byte & 15, not byte & 16, None, 0
        if byte & 32:
            self.noise = data[self.frame]
            self.frame += 1
        if byte & 64:
            steps = (data[self.frame] ^ 128) - 128
            self.frame += 1
        self.period = period(self.note + steps)
        self.age = min(self.age + 1, 255)
        if data[0] & 127 and self.age >= data[0]:
            sway = SWAY[self.age - data[0] & 7]
            deep = self.period >> 7
            self.period += sway * deep
            if self.age == 255:
                self.age -= 8


def period(note: int) -> int:
    """The lowest octave is a table, each higher one half of it, rounded up when the last bit that falls out is set."""
    note += 12
    assert note >= 0
    value = PERIODS[note % 12]
    shifts, carry = note // 12, 0
    for _ in range(shifts):
        value, carry = value >> 1, value & 1
    return value + carry


class Player:
    """What the chip is told, frame by frame: registers 0 to 10."""

    def __init__(self, score: Score, tune: str) -> None:
        self.speed, voices = score.tunes[tune]
        self.voices = [Voice(score, score.encoded(voices[v])) for v in 'ABC']
        self.tick = 1

    def step(self) -> list[int]:
        self.tick -= 1
        if not self.tick:
            self.tick = self.speed
            for voice in self.voices:
                voice.row()
        out, mixer, noise = [], 0x38, None
        for i, voice in enumerate(self.voices):
            voice.sound()
            if not voice.tone:
                mixer |= 1 << i
            if voice.noise is not None:
                mixer &= ~(8 << i)
                noise = voice.noise
            out += [voice.period & 255, voice.period >> 8]
        self.hiss = noise if noise is not None else getattr(self, 'hiss', 0)
        return [*out, self.hiss, mixer, *(v.volume for v in self.voices)]


# ---- the chip -------------------------------------------------------------------------------------
LOUD = [0.0, 0.00999, 0.01445, 0.02106, 0.03070, 0.04555, 0.06450, 0.10736, 0.12659, 0.20499, 0.29221, 0.37284, 0.49253, 0.63532, 0.80558, 1.0]


def render(frames: list[list[int]], frame_t: float = 1 / 50.0):
    """Registers to samples. The chip is stepped at 1/8 of its clock and every fifth step is kept after a low pass."""
    import numpy as np
    rate = CLOCK / 8
    many = round(len(frames) * frame_t * rate)
    edge = np.round(np.arange(len(frames) + 1) * frame_t * rate).astype(int)
    out = np.zeros(many, np.float32)
    lfsr, bits = 1, np.zeros(1 << 17, np.int8)
    for i in range(1 << 17):
        bits[i] = lfsr & 1
        lfsr = lfsr >> 1 | ((lfsr ^ lfsr >> 3) & 1) << 16
    phase, hiss = [0.0] * 3, 0.0
    for f, reg in enumerate(frames):
        n = edge[f + 1] - edge[f]
        t = np.arange(n)
        slow = 2 * max(reg[6] & 31, 1)
        noise = bits[((hiss + t / slow).astype(np.int64)) % ((1 << 17) - 1)]
        hiss += n / slow
        for v in range(3):
            step = 1 / max(reg[2 * v] | (reg[2 * v + 1] & 15) << 8, 1)
            square = ((phase[v] + t * step).astype(np.int64) & 1).astype(np.int8)
            phase[v] = (phase[v] + n * step) % 2
            on = (square | (reg[7] >> v & 1)) & (noise | (reg[7] >> v + 3 & 1))
            out[edge[f]:edge[f + 1]] += on * LOUD[reg[8 + v] & 15]
    taps = 161
    x = np.arange(taps) - taps // 2
    low = np.sinc(x * 2 * 17000 / rate) * np.blackman(taps)
    low /= low.sum()
    size = 1 << 16
    spectrum, whole = np.fft.rfft(low, size), np.zeros(many + size, np.float32)
    for at in range(0, many, size - taps):
        part = np.fft.irfft(np.fft.rfft(out[at:at + size - taps], size) * spectrum, size)
        whole[at:at + size] += part.astype(np.float32)
    sound = whole[taps // 2:taps // 2 + many:5]
    still = np.empty_like(sound)                         # the capacitor behind the chip: no constant part
    level, k = float(sound[0]), 1 - np.exp(-2 * np.pi * 18 / (rate / 5))
    block = 64
    for at in range(0, len(sound), block):
        level += (float(sound[at:at + block].mean()) - level) * min(1, k * block)
        still[at:at + block] = level
    return (sound - still) / 3, rate / 5


def save(path: Path, sound, rate: float, gain: float | None = None) -> None:
    import wave

    import numpy as np
    gain = gain or 0.89 / float(np.abs(sound).max())
    with wave.open(str(path), 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(round(rate))
        f.writeframes((np.clip(sound * gain, -1, 1) * 32767).astype('<i2').tobytes())


def main() -> None:
    score = Score()
    if sys.argv[1:2] == ['listen']:
        folder = Path(sys.argv[2])
        folder.mkdir(parents=True, exist_ok=True)
        for tune in sys.argv[3:] or score.tunes:
            player = Player(score, tune)
            save(folder / f'{tune}.wav', *render([player.step() for _ in range(round(score.seconds(tune) * 50))]), gain=2.0)
            print(tune, f'{score.seconds(tune):.0f} s')
        return
    size = {'instruments': sum(map(len, score.instruments.values())) + 2 * len(score.instruments),
            'patterns': sum(map(len, score.patterns.values())) + 2 * len(score.patterns),
            'orders': sum(len(score.encoded(o)) + 3 for _, v in score.tunes.values() for o in v.values()) + 9 * len(score.tunes), 'periods': 24}
    print(size, sum(size.values()), {t: round(score.seconds(t)) for t in score.tunes})


if __name__ == '__main__':
    main()
