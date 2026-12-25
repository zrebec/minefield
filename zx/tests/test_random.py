#!/usr/bin/env python3
"""The generator of zx-kit in 32 bits, and numbers below a limit out of it, against the same thing in Python."""
from play import Machine


def times(a, b):
    return a * b & 0xFFFFFFFF


def following(state):
    state = state + 0x6D2B79F5 & 0xFFFFFFFF
    t = times(state ^ state >> 15, 1 | state)
    t = (t + times(t ^ t >> 7, 61 | t) & 0xFFFFFFFF) ^ t
    return state, t ^ t >> 14


m, state, checked = Machine(bare=True), 0x12345678, 0
m.poke('seed', *(state >> 8 * i for i in range(4)))
for _ in range(300):
    state, wanted = following(state)
    now = m.call('random')
    assert now[4] << 24 | now[5] << 16 | now[6] << 8 | now[7] == wanted
    checked += 1
for limit in 1, 3, 18, 31, 100, 200, 255:
    for _ in range(200):
        state, word = following(state)
        assert m.call('below', a=limit)[0] == word * limit >> 32
        checked += 1
for limit in 300, 575, 1000:
    for _ in range(100):
        state, word = following(state)
        now = m.call('below16', bc=limit)
        assert now[6] * 256 + now[7] == word * limit >> 32
        checked += 1
print(f'{checked} numbers are those of the web')
