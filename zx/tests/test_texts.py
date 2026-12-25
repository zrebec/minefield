#!/usr/bin/env python3
"""The words: what the web game says too is said with the same words, the numbers in the rules are those of the web game, every text
fits, the program holds exactly these texts, and every one of them is used."""
import json
import re
import unicodedata

from play import EDITIONS, HERE
from texts import CENTRE, LINE, TEXTS, WEB, encode, parts, width

web = json.loads((HERE / 'build/web.json').read_text())


def bare(text):
    """Without colours, accents and double spaces, × as x."""
    text = ''.join(v if kind == 'text' else '#' if kind == 'number' else '' for kind, v in parts(text)).replace('×', 'x').upper()
    return ' '.join(''.join(c for c in unicodedata.normalize('NFD', text) if not unicodedata.combining(c)).split())


said = {name: both for name, *both in TEXTS}
for name, (key, *path) in WEB.items():
    for language, ours in zip(('sk', 'en'), said[name]):
        theirs = web[language][key]
        for step in path:
            theirs = theirs[step]
        theirs = ' '.join(theirs) if isinstance(theirs, list) else theirs
        ours = re.sub(r'^\d/5 ', '', bare(ours.replace(LINE, ' ')))
        assert ours.strip('-: ') == bare(theirs).strip('-: '), f'{name} {language}: {ours!r}, the web says {theirs!r}'

config = web['config']
for name, colour in enumerate(('red', 'cyan', 'gold', 'green')):
    for text in said[f'HELP1_{name}']:
        assert f"+{config['GEM_TIME_BONUS_MS'][colour] // 1000}S" in text, (text, colour)
for language in 0, 1:
    assert f"{config['RED_GEMS_PER_LIFE']} =" in said['HELP1_0'][language] and f"{config['CYAN_GEMS_PER_REVEAL']} =" in said['HELP1_1'][language]
    assert f"{config['GREEN_GEMS_PER_PLANE']} =" in said['HELP1_3'][language]
    assert f"+{config['GEM_SCORE']}" in said['HELP1_5'][language] and f"+{config['GEM_SCORE']}" in said['HELP2_2'][language]
    assert f"+{config['GOLD_SCORE_BONUS']}" in said['HELP2_3'][language] and f"×{config['COMBO_MAX_MULTIPLIER']}" in said['HELP2_1'][language]

for name, *both in TEXTS:
    for text in both:
        for line in text.split(LINE):
            assert width(line) <= 32, (name, line)
        if name in CENTRE and text:
            left = len(re.match(r' *', ''.join(v if k == 'text' else '' for k, v in parts(text)))[0])
            assert abs(left - (32 - width(text.lstrip()) + left) // 2) <= 1 or name.startswith('CHAPTER'), (name, text)

source = (HERE / 'game.asm').read_text()
for number, edition in EDITIONS.items():
    for language, start in ((0, 'texts0'), (1, 'texts1')):
        at = edition.sym[start] - 0x8000
        for i, (name, *both) in enumerate(TEXTS):           # a table of places, and each text ends with 0xFF
            code = bytes(encode(both[language], number))
            place = edition.code[at + 2 * i] + 256 * edition.code[at + 2 * i + 1] - 0x8000
            assert edition.code[place:place + len(code)] == code, f'{number}K {start} {name}'
unused = [name for name, *_ in TEXTS if not re.search(rf'\bT_{name}\b', source) and not re.search(r'\d$|^S_', name)]
assert not unused, unused
print(f'{len(TEXTS)} texts in two languages, {len(WEB)} of them word for word as on the web')
