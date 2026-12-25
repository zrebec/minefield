"""Every word of the game, Slovak and English, in the order of their numbers.

{level} and the like are numbers that the game fills in, always with the same count of digits, so nothing on the line moves; {level.}
with a dot leaves out the zeros at the beginning. {w} {y} {c} {g} {r} {m} {b} are bright inks, the capital letters plain ones, {F} makes
the rest flash; from there to the end of the text. The words are those of src/strings.ts and src/strings.sk.ts where the Spectrum has the
same thing to say (WEB, compared by tests/test_texts.py). The web has no diacritics, the Spectrum has.
"""
from __future__ import annotations

import re

NUMBERS = {'level': 2, 'day': 2, 'combo': 3, 'mines': 3, 'minutes': 2, 'seconds': 2, 'rank': 1, 'rowlevel': 2}
INKS = {'B': 1, 'R': 2, 'M': 3, 'G': 4, 'C': 5, 'Y': 6, 'W': 7, 'b': 9, 'r': 10, 'm': 11, 'g': 12, 'c': 13, 'y': 14, 'w': 15}


def parts(text: str) -> list[tuple[str, str]]:
    """('text', 'LVL:'), ('ink', 'w'), ('flash', 'F'), ('number', 'level') ..."""
    out, rest = [], text
    while rest:
        before, brace, after = rest.partition('{')
        if before:
            out.append(('text', before))
        if not brace:
            break
        name, _, rest = after.partition('}')
        out.append(('flash' if name == 'F' else 'ink' if name in INKS else 'number', name))
    return out


def width(text: str) -> int:
    return sum(len(v) if kind == 'text' else NUMBERS[v.rstrip('.')] if kind == 'number' else 0 for kind, v in parts(text))


WEB: dict[str, tuple] = {}                  # name of the text: where in strings.ts
TEXTS: list[tuple[str, str, str]] = []
CENTRE: set[str] = set()


def add(name: str, sk: str, en: str, web: tuple = (), centre: bool = False) -> None:
    TEXTS.append((name, sk, en))
    if web:
        WEB[name] = web
    if centre:
        CENTRE.add(name)


def screen(name: str, *lines: tuple) -> None:
    """Lines that belong under each other: name0, name1 ..."""
    for i, (sk, en, *web) in enumerate(lines):
        add(f'{name}{i}', sk, en, tuple(web), True)


# the six lines under the field
add('TIME', '{w}ČAS {minutes.}:{seconds}', '{w}TIME {minutes.}:{seconds}')
add('LATE', '{r}{F}ČAS {minutes.}:{seconds}', '{r}{F}TIME {minutes.}:{seconds}')
add('SCORE', '{w}SKÓRE:', '{w}SCORE:')
add('MINES', '{w}MÍNY:{mines}', '{w}MINES:{mines}')
add('IDLE', '{g}PRIES', '{g}SCOUT', ('STR_IDLE',))
add('COMBO', '{y}KOMBO:×{combo.}', '{y}COMBO:×{combo.}')
add('LEVEL', '{c}LVL:{level.}', '{c}LVL:{level.}')
add('DAY', '{y}DEŇ:{day}', '{y}DAY:{day}')
add('NIGHT', '{c}NOC:{day}', '{c}NGT:{day}')
add('LIVES', '{w}ŽIV:', '{w}LIVES:', ('STR_LIVES_LABEL',))
add('RANDOM', '{m}NAH {r}{F}BEZ SKÓRE', '{m} RND {r}{F}NO SCORE')
add('ENEMY', '{y}{F}** LIETADLO **', '{y}{F}** AIRCRAFT **', ('STR_AIRCRAFT',))
add('FRIEND', '{w}{F}** PRIESKUM **', '{w}{F}**  RECON  **', ('STR_FRIENDLY',))

# the title
add('TITLE', '{c}M I N E F I E L D', '{c}M I N E F I E L D', ('STR_TITLE',), True)
add('KIND', '{C}ZX SPECTRUM #K', '{C}ZX SPECTRUM #K', (), True)
screen('HOW', ('{W}Q A O P ALEBO ŠÍPKY: POHYB', '{W}Q A O P OR ARROWS: MOVE'),
       ('{W}F: VLAJKA NA BUNKU PRED TEBOU', '{W}F: FLAG THE CELL AHEAD'),
       ('{W}SYMBOL SHIFT+SMER: VLAJKA TAM', '{W}SYMBOL SHIFT+MOVE: FLAG THERE'),
       ('{W}D: SONAR   E: VÝCHOD   G: GEM', '{W}D: SONAR   E: EXIT   G: GEM'),
       ('{W}H: PAUZA A RADY   M: HUDBA', '{W}H: PAUSE AND HELP   M: MUSIC'),
       ('{g}PREJDI POLE!', '{g}CROSS THE FIELD!', 'STR_GOAL'))
add('START', '{y}{F}SPACE:DENNÉ R:NÁHODNÉ I:PRÍBEH', '{y}{F}SPACE:DAILY R:RANDOM  I:STORY', (), True)
add('OTHER', '{Y}L: ENGLISH  J: NAČÍTAJ Z PÁSKY', '{Y}L: SLOVENSKY  J: LOAD FROM TAPE', (), True)
add('RIGHTS', '{B}(C) 2026', '{B}(C) 2026', (), True)
add('BEST', '{y}NAJLEPŠIE SKÓRE', '{y}HIGH SCORES', ('STR_HIGH_SCORES_HEADER',), True)
add('RANK', '{W}{rank}.', '{W}{rank}.')
add('ROWLEVEL', '{W}LVL:{rowlevel.}', '{W}LVL:{rowlevel.}')

# the date
screen('DATE', ('{y}DENNÉ POLE', '{y}THE DAILY FIELD'), ('{w}NAPÍŠ DNEŠNÝ DÁTUM:', "{w}TYPE TODAY'S DATE:"),
       ('{W}V TEN DEŇ MÁ TO ISTÉ POLE', '{W}ON THAT DAY THE WEB VERSION'), ('{W}AJ HRA NA WEBE.', '{W}HAS THE SAME FIELD.'),
       ('{g}ROK-MESIAC-DEŇ, POTOM ENTER', '{g}YEAR-MONTH-DAY, THEN ENTER'),
       ('{C}CAPS SHIFT+0: ZMAŽE  SPACE: SPÄŤ', '{C}CAPS SHIFT+0: ERASE  SPACE: BACK'))
add('NODAY', '{r}{F}TAKÝ DEŇ NIE JE', '{r}{F}THERE IS NO SUCH DAY', (), True)
add('SOWING', '{y}LIETADLO ZASIEVA POLE...', '{y}THE PLANE IS SOWING THE FIELD...', (), True)

# between the levels
add('DONE', '{g}LEVEL HOTOVÝ!', '{g}LEVEL COMPLETE!', ('STR_LEVEL_COMPLETE',), True)
add('READY', '{c}{F}PRIPRAV SA...', '{c}{F}GET READY...', ('STR_GET_READY',), True)
add('OVER', '{r}KONIEC HRY', '{r}GAME OVER', ('STR_GAME_OVER',), True)
add('POINTS', '{w}SKÓRE: ', '{w}SCORE: ')
add('ANYKEY', '{y}{F}STLAČ KLÁVES', '{y}{F}PRESS ANY KEY', ('STR_PRESS_ANY_KEY',), True)
screen('WON', ('{y}VOJNA SA SKONČILA', '{y}THE WAR IS OVER', 'STR_WIN_TITLE'), ('{g}PÁS JE KONEČNE ČISTÝ', '{g}THE STRIP IS CLEAR AT LAST', 'STR_WIN_LINE1'),
       ('{g}DVE KRAJINY SÚ ZAS SPOLU', '{g}TWO LANDS ARE ONE AGAIN', 'STR_WIN_LINE2'))
for name, sk, en, key in (('TIME', 'ČAS:', 'TIME:', 'time'), ('LEVEL', 'LEVEL:', 'LEVEL:', 'level'), ('STEPS', 'KROKY:', 'STEPS:', 'steps'),
                          ('BACK', 'SPÄŤ:', 'BACKTRACK:', 'backtrack'), ('COMBO', 'NAJ KOMBO:', 'BEST COMBO:', 'combo'),
                          ('DEATHS', 'ÚMRTIA:', 'DEATHS:', 'deaths'), ('GEMS', 'GEMY:', 'GEMS:', 'gems'),
                          ('FLAGS', 'VLAJKY:', 'FLAGS:', 'flags'), ('HITS', 'NA MÍNACH:', 'ON MINES:', 'onMines')):
    add(f'S_{name}', '{w}' + sk, '{w}' + en, ('STAT_LABEL', key))

# H, three pages
add('PAUSED', '{w}** PAUZA **', '{w}** PAUSED **', ('STR_PAUSED',), True)
add('PAGE0', '{y}- OVLÁDANIE -', '{y}- CONTROLS -', ('STR_PAUSE_TITLES', 0), True)
add('PAGE1', '{y}- GEMY -', '{y}- GEMS -', ('STR_PAUSE_TITLES', 1), True)
add('PAGE2', '{y}- SKÓRE -', '{y}- SCORING -', ('STR_PAUSE_TITLES', 2), True)
add('LEAF', '{M}SMER:STRANA  H:SPÄŤ  X:KONIEC', '{M}MOVE:PAGE  H:RESUME  X:QUIT', (), True)
for i, lines in enumerate(([('{c}QAOP {w}ALEBO ŠÍPKY: POHYB', '{c}QAOP {w}OR ARROWS: MOVE'), ('{c}F    {w}VLAJKA PRED TEBA', '{c}F    {w}FLAG THE CELL AHEAD'),
                            ('{c}SYM+ {w}SMER: VLAJKA TAM', '{c}SYM+ {w}MOVE: FLAG THERE'), ('{c}D    {w}SONAR: PÍPNE ZA KAŽDÚ MÍNU', '{c}D    {w}SONAR: A PING FOR EACH MINE'),
                            ('     {W}VYŠŠÍ TÓN: MÍNA JE HORE', '     {W}HIGHER: IT LIES ABOVE YOU'), ('     {W}STÚPA: VPRAVO, KLESÁ: VĽAVO', '     {W}RISING:RIGHT  FALLING:LEFT'),
                            ('     {W}HLASNEJŠIE: BLIŽŠIE', '     {W}LOUDER: CLOSER'), ('{c}E    {w}MAJÁK VÝCHODU', '{c}E    {w}BEACON OF THE EXIT'),
                            ('     {W}PÍPNE 2×: SI V JEHO RADE', '     {W}TWO BEEPS: YOU ARE LEVEL'), ('{c}G    {w}NAJBLIŽŠÍ GEM', '{c}G    {w}THE NEAREST GEM'),
                            ('{c}M    {w}HUDBA ÁNO/NIE', '{c}M    {w}MUSIC ON/OFF')],
                           [('{R}ČERV  {w}+10S  2 = +1 ŽIVOT', '{R}RED   {w}+10S  2 = +1 LIFE'), ('{C}CYAN  {w}+0S   3 = ODKRY MÍNU', '{C}CYAN  {w}+0S   3 = REVEAL A MINE'),
                            ('{Y}ZLAT  {w}+30S  VEĽA BODOV', '{Y}GOLD  {w}+30S  BIG POINTS'), ('{G}ZELEN {w}+5S   2 = LIETADLO', '{G}GREEN {w}+5S   2 = RECON PLANE'),
                            ('', ''), ('{g}KAŽDÝ GEM: +1000 B.', '{g}EVERY GEM: +1000 PTS'), ('{g}PLNÝ BATOH: GEM OSTANE NA POLI', '{g}FULL BAG: GEM LEFT ON FIELD')],
                           [('{w}KAŽDÁ NOVÁ BUNKA: BASE × LEVEL', '{w}EACH NEW CELL: BASE × LEVEL'), ('{w}KOMBO: REŤAZ BUNIEK, AŽ ×2', '{w}COMBO: CHAIN CELLS, UP TO ×2'),
                            ('{w}ZBER GEMU: +1000 (× KOMBO)', '{w}GEM PICKUP: +1000 (× COMBO)'), ('{w}ZLATÝ GEM: +5000 NAVYŠE', '{w}GOLD GEM: +5000 EXTRA'),
                            ('{w}ŠLIAPNUTIE NA MÍNU: 0 B.', '{w}STEPPING ON A MINE: 0 PTS'),
                            ('          {y}- DETEKTOR -', '          {y}- DETECTOR -'),
                            ('{w}PÍPNUTIA PO KROKU: POČET MÍN', '{w}BEEPS AFTER A STEP: MINE COUNT'), ('{Y}ŽLTÉ SVETLÁ: {w}MÍNY TESNE VEDĽA', '{Y}YELLOW LAMPS: {w}MINES BESIDE YOU'),
                            ('{C}MODRÉ: {w}MÍNA O DVE BUNKY ĎALEJ', '{C}CYAN LAMP: {w}A MINE 2 CELLS AWAY'), ('{w}ŠIKMO SA MÍNY NEPOČÍTAJÚ', '{w}DIAGONALS NEVER COUNT'),
                            ('{w}NÁHODNÉ POLE: D RAZ UKÁŽE MÍNY', '{w}RANDOM FIELD: D SHOWS MINES ONCE')])):
    for j, (sk, en) in enumerate(lines):
        add(f'HELP{i}_{j}', sk, en)

# the tape: S in the pause or, for the table alone, on the title, and J on the title
add('KEEP', '{M}S: ULOŽ NA PÁSKU', '{M}S: SAVE TO TAPE', (), True)
screen('SAVE', ('{y}ULOŽENIE NA PÁSKU', '{y}SAVE TO TAPE'), ('{w}ZAPNI NAHRÁVANIE, POTOM ENTER', '{w}START RECORDING, THEN ENTER'), ('{C}SPACE: SPÄŤ', '{C}SPACE: BACK'))
add('SAVING', '{g}{F}UKLADÁM...', '{g}{F}SAVING...', (), True)
add('SAVED', '{g}ULOŽENÉ. VYPNI NAHRÁVANIE.', '{g}SAVED. STOP THE RECORDER.', (), True)
screen('LOAD', ('{y}NAČÍTANIE Z PÁSKY', '{y}LOAD FROM TAPE'), ('{w}PRETOČ PÁSKU A SPUSTI JU', '{w}REWIND THE TAPE AND PLAY IT'), ('{C}SPACE: SPÄŤ', '{C}SPACE: BACK'))
add('LOADING', '{g}{F}NAČÍTAVAM...', '{g}{F}LOADING...', (), True)
add('LOADED', '{g}SKÓRE JE V TABUĽKE', '{g}THE SCORES ARE IN THE TABLE', (), True)
add('TAPEBAD', '{r}{F}CHYBA PÁSKY. SKÚS TO ZNOVA.', '{r}{F}TAPE ERROR. TRY IT AGAIN.', (), True)

# a place in the table
screen('NAME', ('{y}NOVÉ TOP SKÓRE!', '{y}NEW HIGH SCORE!', 'STR_NEW_HIGH_SCORE'), ('{w}ZADAJ MENO:', '{w}ENTER YOUR NAME:', 'STR_ENTER_YOUR_NAME'),
       ('{g}3 PÍSMENÁ ČI ČÍSLICE A ENTER', '{g}3 LETTERS OR DIGITS AND ENTER'), ('{B}CAPS SHIFT+0: ZMAŽ', '{B}CAPS SHIFT+0: DELETE'))

# the story: word for word that of the web, which has no diacritics in Slovak
STORY = [[['VOJNA, KTORÚ NIKTO', 'NEVYHLÁSIL. A NIKTO', 'NEUKONČIL. MEDZI DVOMA', 'KRAJINAMI NECHALI ÚZEMIE', 'NIKOHO. VOLALI HO PÁS.'],
          ['CEZ NOC ICH ROZTRHLI - MATKY', 'OD SYNOV, MILENCOV, PRIATEĽOV.', 'A KAŽDÚ NOC LIETADLO NANOVO', 'ZASEJE SMRŤ, ČO ICH DELÍ.'],
          ['ROKY HĽADALI CESTU K SEBE.', 'POLE POHLTILO KAŽDÉHO, KTO', 'TO SKÚSIL. ŽIADNA CESTA.', 'ŽIADNY NÁVRAT. LEN TICHO', 'PO VÝBUCHU.'],
          ['POTOM JEDEN MUŽ SLEDOVAL,', 'AKO HO ZASIEVAJÚ, A NAŠIEL', 'VZOREC. VYROBIL SI SONAR', 'A ZRAZU POČUL BEZPEČNÚ', 'CESTU.'],
          ['ĽUDIA NECHCELI RISKOVAŤ', 'VLASTNÉ ŽIVOTY - TAK MU DALI', 'DO RÚK ZÁSIELKY: PRE MATKU,', 'PRE LÁSKU, PRE SYNA NA DRUHEJ', 'STRANE. ODNES ICH DOMOV.']],
         [['A WAR NO ONE DECLARED.', 'A WAR NO ONE ENDED.', 'BETWEEN TWO COUNTRIES LAY', "A STRETCH OF NO MAN'S LAND.", 'THEY CALLED IT THE STRIP.'],
          ['OVERNIGHT THEY TORE THEM', 'APART: MOTHERS FROM SONS,', 'LOVERS, FRIENDS. AND EACH', 'NIGHT A PLANE RESEEDS THE', 'DEATH THAT KEEPS THEM APART.'],
          ['FOR YEARS THEY SEARCHED FOR', 'A WAY ACROSS. THE FIELD', 'SWALLOWED ALL WHO TRIED.', 'NO PATH. NO RETURN. ONLY', 'THE SILENCE AFTER THE BLAST.'],
          ['THEN ONE MAN WATCHED HOW', 'THEY SOWED IT, AND FOUND', 'THE PATTERN. HE BUILT A', 'SONAR - AND SUDDENLY HEARD', 'A SAFE WAY THROUGH.'],
          ['THE PEOPLE WOULD NOT RISK', 'THEIR LIVES - SO THEY PRESSED', 'PARCELS INTO HIS HANDS: FOR', 'A MOTHER, A LOVE, A SON', 'ACROSS. CARRY THEM HOME.']]]
CHAPTERS = [('ROZDELENIE', 'THE DIVIDE'), ('ROZTRHNUTÍ', 'TORN APART'), ('NIET CESTY', 'NO WAY ACROSS'), ('BEŽEC', 'THE RUNNER'), ('NOVÁ NÁDEJ', 'NEW HOPE')]
LINE = '\n'
for i in range(5):
    add(f'CHAPTER{i}', *(f'{{y}}  {i + 1}/5  {name}  ' for name in CHAPTERS[i]), ('STR_STORY_TITLES', i), True)
for i in range(5):
    add(f'CARD{i}', *('{w}' + LINE.join(STORY[language][i]) for language in (0, 1)), ('STR_STORY_CARDS', i))
add('SKIP', '{b}{F}ĽUBOVOĽNÁ KLÁVESA = ĎALEJ', '{b}{F}ANY KEY = SKIP', ('STR_STORY_SKIP_HINT',))

TEXTS = [(name, *('' if not t else (lambda n: re.sub(r'^((?:\{\w\})*)', lambda m: m[1] + ' ' * n, t))((32 - width(t)) // 2) if name in CENTRE else t for t in both))
         for name, *both in TEXTS]
INDEX = {name: i for i, (name, _, _) in enumerate(TEXTS)}
assert len(INDEX) == len(TEXTS) < 256

LETTERS = ' ABCDEFGHIJKLMNOPQRSTUVWXYZ.,!-:/?\'()+*=%_'
ACCENTS = {'Á': "A'", 'Í': "I'", 'Ý': "Y'", 'É': "E'", 'Ú': "U'", 'Ó': "O'", 'Š': 'Sv', 'Č': 'Cv', 'Ť': 'Tv',
           'Ž': 'Zv', 'Ľ': 'Lv', 'Ď': 'Dv', 'Ň': 'Nv', 'Ä': 'A"'}
SIGNS = {'×': ['........', '........', '........', '..#...#.', '...#.#..', '....#...', '...#.#..', '..#...#.'],
         '[': ['........', '....###.', '....#...', '....#...', '....#...', '....#...', '....###.', '........'],
         ']': ['........', '.###....', '...#....', '...#....', '...#....', '...#....', '.###....', '........']}
CHARS = '0123456789' + LETTERS + ''.join(ACCENTS) + ''.join(SIGNS)
END, NEWLINE, INK, FLASH, NUMBER = 0xFF, 0xFE, 0xD0, 0xCF, 0xE0


def glyphs(rom: bytes) -> list[int]:
    """The characters of the ROM, the accented ones with the letter moved down, and the signs."""
    marks = {"'": (0x08, 0x10), 'v': (0x28, 0x10), '"': (0x24, 0x00)}
    letter = lambda ch: list(rom[0x3D00 + 8 * (ord(ch) - 32):][:8])                                            # noqa: E731
    out = []
    for ch in CHARS:
        if ch in ACCENTS:
            base, mark = ACCENTS[ch]
            out += [*marks[mark], *letter(base)[1:7]]
        elif ch in SIGNS:
            out += [sum((c == '#') << (7 - i) for i, c in enumerate(row)) for row in SIGNS[ch]]
        else:
            out += letter(ch)
    return out


# On a 48K only the title and the end have music.
ONLY48 = {'HUDBA ÁNO/NIE': 'HUDBA TITULKY ÁNO/NIE', 'MUSIC ON/OFF': 'TITLE MUSIC ON/OFF'}


def worded(text: str, kind: int) -> str:
    """The text as this edition says it."""
    if kind == 48:
        for both, one in ONLY48.items():
            text = text.replace(both, one)
    return text.replace('#', str(kind))


def encode(text: str, kind: int = 48) -> list[int]:
    out = []
    for what, value in parts(worded(text, kind)):
        if what == 'text':
            out += [NEWLINE if c == LINE else CHARS.index(c) for c in value]
        elif what == 'flash':
            out.append(FLASH)
        elif what == 'ink':
            out.append(INK + INKS[value])
        else:
            out.append(NUMBER + [*NUMBERS].index(value.rstrip('.')) + 16 * value.endswith('.'))
    return [*out, END]


for _name, *_both in TEXTS:
    for _text in _both:
        assert all(width(line) <= 32 for line in _text.split(LINE)), (_name, _text, width(_text))
