#!/usr/bin/env python3
"""The original ROM loads the tapes at full length: the TZX of each edition on its machine, the TAP on a 48K. play.py makes the snapshots.

Not one byte of the program may differ. The title picture of the TAP may lose only the dots under the black message of the ROM,
the TZX has a loader of its own, which prints nothing."""
import json
import sys
from pathlib import Path

from skoolkit.snapshot import Snapshot

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / 'tools'))
from build import Web, black_is_paper  # noqa: E402

BANKS = {'48': (0, 1, 2), 'tap': (0, 1, 2), '128': (5, 2, 0)}                          # what the program sees from 0x4000 on, 16K each
MESSAGE = 21, 17                                                    # row and width of "Bytes: game", see tools/build.py


def colours(screen: bytes) -> list[list[int]]:
    """The colour of every pixel, 192 rows. Black is black, bright or not."""
    rows = []
    for y in range(192):
        row = []
        for c in range(32):
            byte = screen[(y & 0xC0) << 5 | (y & 7) << 8 | (y & 0x38) << 2 | c]
            attr = screen[0x1800 + (y >> 3) * 32 + c]
            for bit in range(7, -1, -1):
                colour = attr & 7 if byte >> bit & 1 else attr >> 3 & 7
                row.append(colour and colour + (attr >> 3 & 8))
        rows.append(row)
    return rows


def look(machine: str) -> tuple[str, int, int, int]:
    banks = bytes(Snapshot.get(str(HERE / f'build/loaded{machine}.z80')).ram(-1))
    ram = b''.join(banks[i * 0x4000:(i + 1) * 0x4000] for i in BANKS[machine])
    code = (HERE / f"build/minefield{'128' if machine == '128' else '48'}.bin").read_bytes()
    seen, wanted = colours(ram[:6912]), colours(black_is_paper(bytes(Web().data['scr'])))
    row, width = MESSAGE
    lost = [(x, y) for y in range(192) for x in range(256) if seen[y][x] != wanted[y][x]]
    elsewhere = [1 for x, y in lost if machine != 'tap' or y // 8 != row or x // 8 >= width]
    return machine, sum(a != b for a, b in zip(ram[0x4000:], code)), len(lost), len(elsewhere)


def main() -> None:
    results = [look(machine) for machine in BANKS]
    for machine, program, lost, elsewhere in results:
        print(json.dumps({'machine': machine, 'program_bytes_different': program, 'dots_under_the_message': lost, 'other_dots_lost': elsewhere}))
    sys.exit(any(program or elsewhere for _, program, _, elsewhere in results))


if __name__ == '__main__':
    main()
