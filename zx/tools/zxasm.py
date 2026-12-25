#!/usr/bin/env python3
"""A small two-pass Z80 assembler for game.asm. Opcodes come from SkoolKit; the source also suits sjasmplus."""
from __future__ import annotations

import re
import sys
from pathlib import Path

from skoolkit.z80 import Assembler as Opcodes

assemble = Opcodes().assemble

REGISTERS = set('A B C D E H L I R AF BC DE HL SP IX IY IXH IXL IYH IYL NZ Z NC PO PE P M'.split())
TOKEN = re.compile(r"<<|>>|0x[0-9A-Fa-f]+|\d+|\.?[A-Za-z_][A-Za-z_0-9]*(?:\.[A-Za-z_][A-Za-z_0-9]*)?|\S")


def strip(line: str) -> str:
    out, quoted = '', False
    for ch in line:
        quoted ^= ch == '"'
        if ch == ';' and not quoted:
            break
        out += ch
    return out.rstrip()


def load(path: Path) -> list[tuple[str, int, str]]:
    lines = []
    for number, raw in enumerate(path.read_text().splitlines(), 1):
        text = strip(raw)
        match = re.match(r'\s+include\s+"([^"]+)"', text)
        if match:
            lines += load(path.parent / match.group(1))
        elif text.strip():
            lines.append((path.name, number, text))
    return lines


class Assembler:
    def __init__(self, path: Path) -> None:
        self.lines = load(path)
        self.symbols: dict[str, int] = {}
        self.scope = ''
        self.final = False
        self.guess = 40000

    def value(self, text: str) -> int:
        def name(token: str) -> str:
            if re.match(r'[A-Za-z_.]', token):
                key = self.scope + token if token.startswith('.') else token
                if key in self.symbols:
                    return str(self.symbols[key])
                if self.final:
                    raise ValueError(f'unknown symbol {key}')
                return str(self.guess)
            return '//' if token == '/' else token
        return int(eval(' '.join(name(t) for t in TOKEN.findall(text)), {'__builtins__': {}}))

    def operand(self, text: str, wide: bool) -> str:
        text = text.strip()
        if text.upper() in REGISTERS or text.upper() == "AF'":
            return text
        if text.startswith('(') and text.endswith(')'):
            inner = text[1:-1].strip()
            if inner.upper() in REGISTERS:
                return text
            indexed = re.match(r'(i[xy])\s*([+-])(.*)', inner, re.I)
            if indexed:
                return f'({indexed[1]}{indexed[2]}{self.value(indexed[3])})'
            return f'({self.value(inner) & 0xFFFF})'
        value = self.value(text)
        return str(value & 0xFFFF if value >= 0 or wide else value & 0xFF)

    def one(self, text: str, address: int) -> bytes:
        word, _, rest = text.strip().partition(' ')
        word = word.lower()
        args = [a.strip() for a in rest.split(',')] if rest.strip() else []
        if word == 'db':
            return bytes(self.value(a) & 0xFF for a in args)
        if word == 'dw':
            return b''.join((self.value(a) & 0xFFFF).to_bytes(2, 'little') for a in args)
        if word == 'ds':
            return bytes(self.value(args[0]))
        relative = word in ('jr', 'djnz')
        if relative and not self.final:
            return bytes(2)
        condition = word in ('jr', 'jp', 'call', 'ret') and args and args[0].upper() in 'NZ Z NC C PO PE P M'.split()
        wide = relative or word == 'ld' and args[0].upper() in ('BC', 'DE', 'HL', 'SP', 'IX', 'IY')
        operands = [args[0], *(self.operand(a, wide) for a in args[1:])] if condition else [self.operand(a, wide) for a in args]
        code = assemble(f"{word} {','.join(operands)}".strip().upper(), address)
        if not code:
            raise ValueError(f'cannot assemble: {text.strip()} -> {operands}')
        return bytes(code)

    def run(self) -> tuple[int, bytes]:
        for self.final in (False, True):
            address = origin = 0
            out = bytearray()
            self.scope = ''
            for file, number, text in self.lines:
                try:
                    match = re.match(r'(\.?[A-Za-z_][\w]*):?\s*(.*)$', text) if not text[0].isspace() else None
                    if match:
                        label, text = match[1], match[2]
                        equ = re.match(r'equ\s+(.*)$', text, re.I)
                        if equ:
                            self.symbols[label] = self.value(equ[1])
                            continue
                        if label.startswith('.'):
                            key = self.scope + label
                        else:
                            key = self.scope = label
                        if not self.final and key in self.symbols:
                            raise ValueError(f'{key} defined twice')
                        self.symbols[key] = address
                    text = text.strip()
                    if not text:
                        continue
                    if text.lower().startswith('org '):
                        address = origin = self.value(text[4:])
                        continue
                    try:
                        code = self.one(text, address)
                    except ValueError:
                        if self.final:
                            raise
                        self.guess = 1          # a forward constant used as a byte: only its size matters now
                        code = self.one(text, address)
                        self.guess = 40000
                    out += code
                    address += len(code)
                except Exception as error:
                    raise SystemExit(f'{file}:{number}: {error}') from error
        return origin, bytes(out)


if __name__ == '__main__':
    start, binary = Assembler(Path(sys.argv[1])).run()
    Path(sys.argv[2]).write_bytes(binary)
    print(f'{len(binary)} bytes at {start:#06x}')
