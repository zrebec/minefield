#!/usr/bin/env python3
"""test_tape.py <48 or 128>: decode the WAV the way the ROM listens - time between edges - also after damage a cable or a deck would do."""
import json
import sys
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / 'tools'))


def decode(signal: np.ndarray, rate: int) -> list[bytes]:
    """Edges with hysteresis, then pilot, sync and bits by the length of a pulse pair (ROM threshold ~ 2400 T)."""
    level, edges, high = 0.12 * np.abs(signal).max(), [], signal[0] > 0
    above, below = signal > level, signal < -level
    for i in np.flatnonzero(above | below):
        if above[i] != high:
            high = bool(above[i])
            edges.append(i)
    lengths = np.diff(edges) * 3_500_000 / rate
    blocks, i = [], 0
    while i < len(lengths):
        run = 0
        while i < len(lengths) and 1800 < lengths[i] < 2600:
            run, i = run + 1, i + 1
        if run < 256:
            i += 1
            continue
        i += 2                                                  # sync
        bits = []
        while i + 1 < len(lengths) and lengths[i] < 2600 and lengths[i + 1] < 2600:
            bits.append(lengths[i] + lengths[i + 1] > 2565)
            i += 2
        data = np.packbits(np.array(bits[:len(bits) // 8 * 8], bool)).tobytes()
        blocks.append(data)
    return blocks


def main() -> None:
    edition = sys.argv[1]
    raw = (HERE / f'build/minefield{edition}.tzx').read_bytes()
    expected, i = [], 10
    while i < len(raw):
        n = raw[i + 3] + 256 * raw[i + 4]
        expected.append(raw[i + 5:i + 5 + n])
        i += 5 + n
    with wave.open(str(HERE / f'build/minefield{edition}.wav')) as f:
        rate = f.getframerate()
        clean = np.frombuffer(f.readframes(f.getnframes()), np.uint8).astype(np.float32) - 128
    rng = np.random.default_rng(1)
    kernel = np.sinc(np.arange(-24, 25) * 2 * 5000 / rate) * np.hamming(49)
    kernel /= kernel.sum()
    muffled = np.convolve(clean, kernel, 'same').astype(np.float32)
    cases = {
        'clean': clean,
        'inverted': -clean,
        'quiet_noise': clean * 0.2 + rng.normal(0, 0.9, clean.size),
        'muffled_5khz': muffled,
        'fast_4pct': np.interp(np.arange(0, clean.size - 1, 1.04), np.arange(clean.size), clean),
        'slow_4pct': np.interp(np.arange(0, clean.size - 1, 0.96), np.arange(clean.size), clean),
    }
    result = {}
    for name, signal in cases.items():
        got = decode(signal, rate)
        result[name] = len(got) == len(expected) and all(g[:len(e)] == e for g, e in zip(got, expected))
    print(json.dumps(result))
    sys.exit(not all(result.values()))


if __name__ == '__main__':
    main()
