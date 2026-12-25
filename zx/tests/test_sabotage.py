#!/usr/bin/env python3
"""Break one thing in the Z80 game at a time: the tests must notice every one, or they prove nothing.

    test_sabotage.py [part of a name]           all.sh has to run before, it leaves the games in build/traces"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / 'tools'))
import build  # noqa: E402
from zxasm import Assembler  # noqa: E402

SOURCE, TAPE = (HERE / 'game.asm').read_text(), (HERE / 'tape.asm').read_text()
GAMES = [line.split() for line in (HERE / 'tests/games.txt').read_text().splitlines()]
PICTURES = [line.split() for line in (HERE / 'tests/pictures.txt').read_text().splitlines()]
NOP = '        nop\n'
RULES, FIELD, PICTURE, SOUND, KEYS, MUSIC, WALK, MEMORY = 'rules', 'field', 'picture', 'sound', 'keys', 'music', 'walk', 'memory'
MOVED, HANDS, TAPES = 'moved', 'hands', 'tapes'             # the three parts of test_save.py
BROKEN = {                      # what is wrong: (right code, wrong code, the test that must see it)
    # the generator and the field
    'the fence gaps may be five rows apart': ('        add a,e\n        add a,6\n.row:', '        add a,e\n        add a,5\n.row:', FIELD),
    'fields without a way are kept': ('        call solvable\n        jr z,.again ', '        call solvable\n        nop\n        nop         ', FIELD),
    'traps are not repaired': ('        call traps\n', 3 * NOP, FIELD),
    'the first plane comes at any time': ('        ld hl,first1            ;', '        ld hl,later             ;', FIELD),
    'the first level has snow': ('        ld a,(level)\n        or a\n        jr z,.grass\n', '        ld a,(level)\n        or a\n        nop\n        nop\n', FIELD),
    # his steps
    'a step is one frame longer': ('        ld a,e\n        cp STEP+1\n', '        ld a,e\n        cp STEP+2\n', RULES),
    'the last wish does not count': ('        inc a\n        ld (buffer),a\n        ret\n', '        inc a\n' + 3 * NOP + '        ret\n', RULES),
    'he leaves through the fence on the left': ('        cp RIGHT\n        jr z,.go\n', '        cp RIGHT\n        jr .go\n', RULES),
    'buildings do not stop him': ('        jr c,.edge\n        bit SOLID,(hl)\n        jr nz,blocked\n', '        jr c,.edge\n        bit SOLID,(hl)\n' + 2 * NOP, RULES),
    'steps back do not count': ('.plain: or a\n        jr z,.claim\n        ld hl,backs\n        call more\n', '.plain: or a\n        jr z,.claim\n        ld hl,backs\n' + 3 * NOP, RULES),
    # points and gems
    'the chain breaks later': ('        ld a,125                ; two', '        ld a,126                ; two', RULES),
    'the chain has no limit': ('        cp 10\n        ret c\n.most:  ld a,10\n', '        ret\n' + NOP + '.most:  ld a,10\n', RULES),
    'gold brings a tenth': ('        ld de,0x5000            ; gold', '        ld de,0x0500            ; gold', RULES),
    'a full bag still takes gems': ('        cp 32\n        jp nc,.warn\n', '        cp 33\n        jp nc,.warn\n', RULES),
    'one red gem is a life': ('        ld a,(hl)\n        cp 2\n        ret c\n        dec (hl)\n        dec (hl)\n        ld hl,lives\n', '        ld a,(hl)\n        cp 1\n        ret c\n        dec (hl)\n        dec (hl)\n        ld hl,lives\n', RULES),
    'cyan gems show nothing': ('        push hl\n        call giveaway\n        pop hl\n', '        push hl\n        or a\n' + 2 * NOP + '        pop hl\n', RULES),
    'a gem brings no time': ('        ld (tsec),hl\n        ld hl,dirty\n        ld a,(hl)\n        or 0x62 ', 3 * NOP + '        ld hl,dirty\n        ld a,(hl)\n        or 0x62 ', RULES),
    # mines and flags
    'a cluster is a plain mine': ('        and 3\n        dec a\n        jr nz,.single\n', '        and 3\n        dec a\n        jr .single\n', RULES),
    'he keeps his place after a mine': ('.again: call origin\n        ld (cellp),hl\n', '.again: call origin\n' + 3 * NOP, RULES),
    'the explosion is a frame shorter': ('        ld a,30                 ; 600 ms\n        ld (flash),a\n', '        ld a,29                 ; 600 ms\n        ld (flash),a\n', RULES),
    'the night goes on after a mine': ('        ld a,0\n        ld (night),a\n', '        ld a,0\n' + 3 * NOP, RULES),
    'flags while he walks': ('        ld a,(phase)\n        ld hl,walk\n        or (hl)\n        ret nz\n        ld a,c\n        call ahead\n', '        ld a,(phase)\n        ld hl,walk\n        or a\n        ret nz\n        ld a,c\n        call ahead\n', RULES),
    'a flag on a grave': ('        cp GRAVE\n        ret z\n        set FLAG,(hl)\n', '        cp GRAVE\n        nop\n        set FLAG,(hl)\n', RULES),
    'flags on mines are not counted': ('        ld hl,onmines\n        call nz,more\n', '        ld hl,onmines\n' + 3 * NOP, RULES),
    # planes
    'planes fly a pixel slower': ('        ld de,1\n        ld a,(ix+P_PART)\n        add a,23\n', '        ld de,1\n        ld a,(ix+P_PART)\n        add a,13\n', RULES),
    'the bombs fall too soon': ('        ld a,SECOND\n        ld (fuse),a\n', '        ld a,SECOND-1\n        ld (fuse),a\n', RULES),
    'the friend shows no mines': ('        set SHOWN,(hl)\n        set AHEAD,(hl)\n', 4 * NOP, RULES),
    'the friend shows all at once': ('        set AHEAD,(hl)\n        push hl\n', 2 * NOP + '        push hl\n', PICTURE),
    'the night has as many steps as the day': ('        ld (hl),NIGHTLONG\n', '        ld (hl),DAYLONG\n', RULES),
    'the pause does not stop the clock': ('        ld (woken),a\n        ld (hl),2\n', '        ld (woken),a\n        ld (hl),1\n', RULES),
    # the picture
    'dusk does not come': ('.dusk:  call dusk\n', '.dusk:' + 3 * NOP, PICTURE),
    'new mines go dark at daybreak': ('        ld a,(newlit)           ; mines', '        xor a                   ; mines', PICTURE),
    'an old banner leaves a star behind': ('        cp 32\n        ret z\n        jp blankrow\n', '        cp 32\n        ret\n' + 3 * NOP, PICTURE),
    'the detector sleeps': ('huds:   dw detector,points5', 'huds:   dw sun,points5', PICTURE),
    'hearts are not taken away': ('huds:   dw detector,points5,right,left,sun,sack,clock,hearts', 'huds:   dw detector,points5,right,left,sun,sack,clock,sun', PICTURE),
    'the field stays white after a mine': ('.over:  call dark\n        ld hl,lives\n', '.over:' + 3 * NOP + '        ld hl,lives\n', PICTURE),
    'every ground is grass': ('        ld (land),hl\n', 3 * NOP, PICTURE),
    # sounds
    'the sonar hears six cells far': ('        ld a,b\n        cp 6\n        jr nz,.ring\n', '        ld a,b\n        cp 7\n        jr nz,.ring\n', SOUND),
    'the sonar looks across the edge': ('        add a,d\n        cp 32\n        ret nc\n', '        add a,d\n        cp 32\n' + NOP, SOUND),
    'the second sound cuts off the first': ('say:    ld a,(said)\n        or a\n        jr nz,.after\n', 'say:    ld a,(said)\n        or a\n' + 2 * NOP, RULES + ' never'),
    'a pulse gets lost': ('        call tone\n        ld (ephase),hl\n', '        call tone\n' + 3 * NOP, SOUND),
    'every second look is at another tone': ('        pop hl\n        pop de\n        pop bc\n        ld a,(edge)\n', '        pop hl\n        pop bc\n        pop bc\n        ld a,(edge)\n', SOUND),
    'sounds last a frame longer': ('        ld a,(eleft)\n        dec a\n        jr nz,.same\n', '        ld a,(eleft)\n        sub 1\n        jr nc,.same\n', SOUND),
    # keys
    'a held key repeats sooner': ('        ld a,60                 ; 1200', '        ld a,50                 ; 1200', KEYS),
    'flags with SYMBOL SHIFT move him': ('        call .asked\n        ld c,a\n        ld a,(ROWS+15)\n        and 2\n', '        call .asked\n        ld c,a\n        xor a\n' + 4 * NOP, KEYS),
    'nine keys overrun the queue': ('        cp 8\n        jr nc,.full\n', '        cp 12\n        jr nc,.full\n', KEYS),
    'a bouncing key counts twice': ('        or e\n        ld (hl),a\n        dec hl\n        ld a,d\n', '        ld a,e\n        ld (hl),a\n        dec hl\n        ld a,d\n', KEYS),
    # music
    'the drum moves with the chords': ('        jr nz,.drum             ; it', '        nop\n        nop                     ; it', MUSIC),
    'a chord stays where it is': ('        add a,(ix+V_SHIFT)\n', 3 * NOP, MUSIC),
    'no note sways': ('        sub e\n        jr c,.steady\n', '        sub e\n        jr .steady\n', MUSIC),
    'the periods are not rounded': ('        jr nc,.exact\n        inc hl\n', '        jr nc,.exact\n' + NOP, MUSIC),
    'effects do not soften the music': ('        sub 4\n        jr nc,.soft\n', '        sub 0\n        jr nc,.soft\n', MUSIC),
    'an effect sounds like a drum': ('        ld (hl),0x38            ;', '        nop\n        nop                     ;', MUSIC),
    'an effect on the chip is half as high': ('divide: ld hl,4\n', 'divide: ld hl,8\n', MUSIC),
    # two things at once
    'a cluster paints outside the field': ('        jr nz,.solid            ;', '        jr nz,.next             ;', 'edge_clusters'),
    'a plane leaves its colour behind': ('        ld a,(lit)              ; a white field: its colours are put away and would come back without this\n        or a\n        ret nz\n', '        ld a,(lit)\n        or a\n        nop\n', 'plane_and_mine'),
    'NO SCORE leaves a blinking bar': ('        ld a,0x47               ; NO SCORE blinks\n        ld (glyph.attr+1),a\n', '        ld a,0x47\n' + 3 * NOP, 'no_score'),
    'the help opens during the explosion': ('        ld a,(phase)\n        or a\n        jp z,pausepage\n', '        ld a,(phase)\n        or a\n        jp pausepage\n', 'pause_and_mine'),
    'the clock runs below zero': ('        or h\n        or l\n        jr z,.last\n        ld hl,tsub\n', '        or h\n        or l\n' + 2 * NOP + '        ld hl,tsub\n', 'last_moment'),
    'night hides what D shows': ('        ld a,(peek)\n        or a\n        jr nz,.skip\n', '        ld a,(peek)\n        or a\n' + 2 * NOP, 'shown_at_dusk'),
    'a late frame swallows the warning': ('.back:  ld hl,eleft             ; nothing was heard in this one, so the effect gets it back,\n        inc (hl)\n', '.back:  ld hl,eleft\n        ret\n', 'warning_at_dusk'),
    'without music there is no sound at the end': ('tuned:  ld a,(quiet)\n        dec a\n        ret z\n', 'tuned:  ld a,(quiet)\n        dec a\n        nop\n', 'without_music 128'),
    'the end without music is that of a loser': ('        ld a,SONG_WON\n        ld hl,s_done\n', '        ld a,SONG_WON\n        ld hl,s_step0\n', 'without_music'),
    'a key cuts off the beeps': ('.warns: ld a,1\n        ld (said),a\n', '.warns: ld a,1\n' + 3 * NOP, 'count_first'),
    'E and D wait twice': ('        cp e                    ; it waits there already: E and then D is one answer, the last one\n        ret z\n', '        cp e\n        nop\n', 'count_first'),
    'the fanfare comes before the warning': ('        call around             ; the warning does not wait for the fanfare\n        call commit.warned\n', '        call around\n' + 3 * NOP, 'gem_and_mine'),
    'D is not heard after E': ('        ld (de),a\n        ld (swept),a\n', '        ld (de),a\n' + 3 * NOP, 'answers_to_d'),
    'a plane sounds into an answer': ('        or a\n        jr nz,.none\n        ld a,e\n', '        or a\n' + 2 * NOP + '        ld a,e\n', 'clean_planes'),
    'a plane rattles': ('        cp 5\n        jr nz,.none\n', '        cp 5\n' + 2 * NOP, 'clean_planes'),
    'a plane is as loud as an answer': ('        srl c\n        srl c\n', 4 * NOP, 'clean_planes 128'),
    'a slow plane stops swaying': ('        ld (hl),256-40 ', '        ld (hl),255    ', 'clean_planes 128'),
    'the speaker rattles beside the chip': ('        ld a,(speaker)\n        or a\n        jr z,.rest\n', '        ld a,(speaker)\n        or a\n' + 2 * NOP, 'clean_planes 128'),
    'D starts again and again': ('.new:   ld (hl),1\n', '.new:   ld (hl),0\n', 'answers_to_d'),
    'M is not heard between the levels': ('        cp C_M\n        call z,hush\n        jr .key\n', '        cp C_M\n' + 3 * NOP + '        jr .key\n', 'music_key'),
    'X takes the points away': ('        ld a,(daily)\n        or a\n        jp z,title\n        jp over\n', '        ld a,(daily)\n        or a\n        jp z,title\n        jp title\n', 'leaving_early'),
    'a random field is one of 128': ('        ld a,(patience)\n        add a,(hl)\n', '        ld a,(ticks)\n        add a,(hl)\n', 'first_seeds'),
    'the pause always starts the clock': ('.on:    ld a,(woken)\n', '.on:    ld a,1\n        nop\n', WALK),
    # screens, texts, the table
    'the thirtieth of February exists': ('        ld a,T_NODAY\n', '        ld a,T_SKIP\n', WALK),
    'DELETE writes a zero': ('        ld a,(ROWS)             ; CAPS SHIFT and 0 are DELETE\n', '        xor a\n' + 2 * NOP, WALK),
    'DELETE writes a zero into the name': ('        ld a,(ROWS)             ; CAPS SHIFT and 0 are DELETE,', '        xor a\n        nop\n        nop                     ; CAPS SHIFT and 0 are DELETE,', WALK),
    'a name has no digits': ('        cp 10\n        jr nc,.fits\n', '        cp 10\n        jr c,.key\n', WALK),
    'an arrow writes a digit': ('        jr nz,.key\n        or e\n', '        jr nz,.fits\n        or e\n', WALK),
    'the story cannot be skipped': ('.all:   call .letter            ;', '.all:   nop\n        nop\n        nop                     ;', WALK),
    'letters write over the counters': ('glyph:  push bc\n        push de\n        ld l,a\n', 'glyph:  push bc\n        push bc\n        ld l,a\n', WALK),
    'the best score comes last': ('        pop hl\n        jr z,.next\n        ccf\n        ret c\n', '        pop hl\n        jr z,.next\n        nop\n        ret c\n', WALK),
    'a run without a date gets into the table': ('ranked: ld a,(daily)\n        or a\n        ret z\n', 'ranked: ld a,(daily)\n        or a\n        nop\n', WALK + ' never'),
    'the title keeps the border of the game over': ('        ld (edge),a             ; the tune', '        nop\n        nop\n        nop                     ; the tune', WALK),
    'the last level has a next one': ('        cp 9\n        jr z,.last\n', '        cp 10\n        jr z,.last\n', WALK),
    # the tape
    'another field comes from the tape': ('        dw MAP,576\n        dw table', '        dw MAP+1,576\n        dw table', MOVED),
    'the tape forgets what the pause has interrupted': ('.next:  push af\n        ld c,(hl)\n        inc hl\n        ld b,(hl)\n        inc hl\n        push bc\n', '.next:  push af\n        ld c,(hl)\n        inc hl\n        ld b,(hl)\n        inc bc\n        inc hl\n        push bc\n', HANDS),
    'the walls around the field are missing': ('        ld (hl),MARGIN\n        ldir\n        scf\n', '        ld (hl),GROUND\n        ldir\n        scf\n', TAPES),
    'a changed tape is taken for good': ('.sign:  ld a,(de)\n        cp (hl)\n        jr nz,.bad\n', '.sign:  ld a,(de)\n        cp (hl)\n' + 2 * NOP, TAPES),
    'any file is taken for a save': ('.same:  ld a,(de)\n        cp (hl)\n        jr nz,.header ', '.same:  ld a,(de)\n        cp (hl)\n        nop\n        nop ', TAPES),
    'saving changes the dice': ('        ld de,seed\n        ld c,4\n        ldir\n', '        ld de,seed\n        ld c,4\n' + 2 * NOP, TAPES),
    'nobody waits for SPACE to go up': ('        rra\n        jr c,.held\n', '        rra\n' + 2 * NOP, TAPES),
    'one score is two lines': ('        call .known\n        jr z,.skip\n', '        call .known\n' + 2 * NOP, HANDS),
    'an empty table can be saved': ('.keep:  call scored\n        jr z,.key\n', '.keep:  call scored\n' + 2 * NOP, HANDS),
    'a table comes back as a run': ('        xor a                   ; no run, only the table\n        ld (runs),a\n', '        xor a\n' + 3 * NOP, HANDS),
    'S before the pause saves in it': ('        ld (psave),a\n        ld hl,s_pause\n', 3 * NOP + '        ld hl,s_pause\n', HANDS),
    'the old memory counts': ('        ld (hl),0\n        ldir\n', '        nop\n        nop\n        ldir\n', MEMORY + ' never'),
}
BROKEN = {name: item for name, item in BROKEN.items() if 'never' not in item[2]}
BROKEN_TAPE = {
    'the tone has the colours of the ROM': ('OTHER   equ 3\n', 'OTHER   equ 7\n'),
    'an error starts the game': ('        ret c\n        rst 8\n', '        ret\n        rst 8\n'),
    'one byte of the game is missing': ('        ld de,LENGTH\n', '        ld de,LENGTH-1\n'),
    'long bits are heard as short ones': ('        ld a,0xCB\n', '        ld a,0xE5\n'),
}


def jobs(test: str):
    if test == RULES:
        return [['test_rules.py', str(HERE / f'build/traces/game-{i}.json'), d, l, s] for i, (d, l, _, s) in enumerate(GAMES, 1)]
    if test == PICTURE:
        return [['test_picture.py', str(HERE / f'build/traces/picture-{i}.json'), d, l, *['sk'] * (s == 'sk'), '1'] for i, (d, l, _, s) in enumerate(PICTURES, 1)]
    if test == FIELD:
        return [['test_field.py', '2027-02-01', '30', '11']]
    if test in (MOVED, HANDS, TAPES):
        d, l, _, s = GAMES[4]
        return [['test_save.py', *{MOVED: ['game', str(HERE / 'build/traces/game-5.json'), d, l, s], HANDS: ['keys', '48', '48', 'en'], TAPES: ['tape']}[test]]]
    if '_' in test:
        name, _, kind = test.partition(' ')
        return [['test_details.py', kind or '48', name]]
    return {SOUND: [['test_sound.py']], KEYS: [['test_keys.py', '1']], MUSIC: [['test_music.py', 'chip']], WALK: [['test_walk.py', 'sk']], MEMORY: [['test_memory.py']]}[test]


def run(folder: Path, job: list[str]) -> bool:
    try:
        done = subprocess.run([sys.executable, HERE / 'tests' / job[0], *job[1:]], capture_output=True, text=True, env={**os.environ, 'ZX': str(folder)}, timeout=100)
    except subprocess.TimeoutExpired:
        return True
    assert not done.returncode or 'Traceback' not in done.stderr or 'AssertionError' in done.stderr or 'SystemExit' in done.stderr, done.stderr[-700:]
    return bool(done.returncode)


def attempt(item: tuple) -> tuple[str, str]:
    name, (right, wrong, test) = item
    assert SOURCE.count(right) == 1, f'{name}: {SOURCE.count(right)} places'
    with tempfile.TemporaryDirectory() as place:
        folder = Path(place)
        (folder / 'build').mkdir()
        (folder / 'game.asm').write_text(SOURCE.replace(right, wrong))
        for file in 'web.mjs', 'web.json', 'loaded48.z80':
            (folder / 'build' / file).symlink_to(HERE / 'build' / file)
        for edition in build.EDITIONS:
            (folder / 'build/data.inc').write_text(build.data_inc(edition))
            assembler = Assembler(folder / 'game.asm')
            (folder / f'build/minefield{edition}.bin').write_bytes(assembler.run()[1])
            (folder / f'build/minefield{edition}.json').write_text(json.dumps(assembler.symbols))
        return name, next((job[0] + ' ' + ' '.join(job[1:3])[-24:] for job in jobs(test) if run(folder, job)), '')


def attempt_tape(item: tuple) -> tuple[str, str]:
    name, (right, wrong) = item
    assert TAPE.count(right) == 1, f'{name}: {TAPE.count(right)} places'
    with tempfile.TemporaryDirectory() as place:
        folder = Path(place)
        (folder / 'build').mkdir()
        (folder / 'tape.asm').write_text(TAPE.replace(right, wrong))
        for edition in build.EDITIONS:
            for file in f'minefield{edition}.json', f'minefield{edition}.bin':
                (folder / 'build' / file).symlink_to(HERE / 'build' / file)
        blocks = build.striped_blocks(build.black_is_paper(bytes(build.Web().data['scr'])), (HERE / 'build/minefield48.bin').read_bytes(), folder)
        (folder / 'build/minefield48.tzx').write_bytes(build.tzx(blocks))
        return name, 'test_stripes.py' if run(folder, ['test_stripes.py']) else ''


def main() -> None:
    chosen = lambda broken: [item for item in broken.items() if sys.argv[1:] == [] or sys.argv[1] in item[0]]   # noqa: E731
    wrong = [f'{name}: {SOURCE.count(item[0])} places' for name, item in chosen(BROKEN) if SOURCE.count(item[0]) != 1]
    if wrong:
        sys.exit('\n'.join(wrong))
    with ThreadPoolExecutor(6) as pool:
        found = {**dict(pool.map(attempt_tape, chosen(BROKEN_TAPE))), **dict(pool.map(attempt, chosen(BROKEN)))}
    for name, where in found.items():
        print(f'{name:<44}', f'noticed by {where}' if where else 'NOT NOTICED')
    print(f'{sum(map(bool, found.values()))} of {len(found)} noticed')
    sys.exit(not all(found.values()))


if __name__ == '__main__':
    main()
