# Minefield for the ZX Spectrum

The game of this repository written again in Z80 assembler for a real Spectrum, Slovak and English. Two tapes from one source:

- **48K**: any Spectrum. The title and the end have a tune for the speaker (or for an AY chip, if there is one), the game has its beeps.
- **128K**: the same game with twelve tunes for the AY chip: title, five chapters of the story, three kinds of ground, a field
  done, game over, the end of the war.

| File in `build/` | What for |
|---|---|
| `minefield48.tzx`, `minefield128.tzx` | emulators, TZXDuino and the like; a loader of their own draws the stripes in other colours |
| `minefield48.wav`, `minefield128.wav` | the same tapes as sound: a tape recorder or a phone, into the EAR socket of the real machine |
| `minefield48.tap`, `minefield128.tap` | the same games for the loader in the ROM; for cards like the divMMC and for fast loading |
| `minefield-zx.html` | both games with a small emulator in one file, to try them in a browser; it types today's date by itself |

On the machine: `LOAD ""` (keys `J`, then SYMBOL SHIFT with `P` twice), ENTER, start the tape. On a 128K the "Tape Loader" of the
menu does it. It takes a little less than three minutes and starts by itself.

## The keys

`Q A O P` or `7 6 5 8` move, `F` flags the cell ahead, SYMBOL SHIFT and a direction flags the cell there, `D` sonar, `E` beacon of
the exit, `G` a ping towards the nearest gem, `H` pause and help, also before
the first step, `X` in the pause ends the run (a daily one with its result), `S` in the pause saves it to a tape, `M` music. On the
title `SPACE` is the daily field, `R` a random one, `I` the story, `L` the other language, `J` loads from a tape, and as soon as there
is a score `S` saves the table.

## What is the same and what is not

A daily field needs today's date, because a Spectrum does not know it. From then on everything is that of the web game on the same
day: the fields of all ten levels, points, gems, the flights and the bombs, day and night, the footsteps and the warnings.

- One cell of the field is one character cell, so nothing clashes. A man or a plane owns the cells that it touches. The third
  picture of the story was drawn again in 38 cells that had more than two colours on the web.
- A name in the table may have digits, and `CAPS SHIFT` and `0` delete. The web takes only letters.
- With an AY the chip plays the beeps and the planes too, and the music gives one voice to each of them. The speaker cannot hold a tone
  while the processor paints a plane: that made a hole of a fifth in every frame, and it rattled. So on a 48K a plane is ten short beats
  a second, each within one frame, and it is silent while anything else sounds.
- One loudspeaker has no left and right: a ping rises towards something on the right and falls towards something on the left.
- Nothing speaks.
- The web saves a run by itself and deletes the save when the run is over. Here the player saves to a tape, about eleven seconds, and
  nobody can delete that: the same pause can be loaded again and again. It comes back to the frame, with its combo and with a plane in
  the air, where the web forgets the combo and lets the plane start again.
- A new field takes about two seconds to sow, in rare cases thirteen.
- A warning is never cut short by a key: the sound of `F`, `D`, `E`, `G` or `H` waits until the beeps can be counted.
- `H` opens the help before the first step too, and the help explains the detector.
- The bombs of a plane are placed one try in a frame, so the last one may be there up to 0.4 s later than on the web.
- The web looks for a field with a way through up to 64 times and then digs one. Here nobody digs: for every date
  until 24 December 2036 ten tries are enough.

## Building

    python3 -m venv zx/.venv && zx/.venv/bin/pip install skoolkit pillow numpy
    npm install
    zx/.venv/bin/python zx/tools/build.py

Texts, sounds, tunes of the story, sprites, the loading picture and all numbers of the rules come from `src/` when the tapes are
built. `build.py fast` leaves that out and takes what the last build has read. `build/` is ignored by git.

| | |
|---|---|
| `game.asm` | the program, sjasmplus syntax |
| `tape.asm` | the loader of the TZX and the WAV; the three colours are at its beginning |
| `music.txt` | the notes and the instruments, its first lines say how to read them |
| `tools/web.ts`, `tools/web.mjs` | read the web game: the data for the tape and a bundle of the rules for the tests |
| `tools/music.py` | makes data of the music; `music.py listen <folder>` writes a WAV of every tune |
| `tools/texts.py` | every word in both languages |
| `tools/build.py`, `tools/zxasm.py` | data, tapes, WAV; the assembler |
| `page/` | the emulator and the page around it |

Memory: `0x8000` program and data, `0xE100` the field, `0xE400` its colours while it flashes, `0xE700` work space for the search of
a way, `0xEA00` what is saved to a tape or loaded from it, `0xF000` variables, `0xFD00` the stack, `0xFE00` the table of the interrupt.

## A saved run

One file on the tape, a header `MINEFIELD` of the type CODE and 804 bytes: date and generator, everything of the run and of the level,
the 576 cells, the five best scores, and a hash of all that. It is the same for both editions. A file without a run brings only the
scores. Loading adds its scores to those that are there. The two tape routines of the ROM do the work, entered at `0x04C6` and `0x0562`,
where emulators and a divMMC look for them; nothing else in the ROM is called. The page in the browser has no ROM, does these two by
itself and keeps the last save in the browser.

## Tests

    zx/tests/all.sh

About two minutes; `all.sh quick` leaves out the sabotage. Everything runs in emulated machines, most of it from the original ROM and
the whole tape at full length, with the delays of the ULA.

- **The rules** (`test_rules.py`): somebody plays the web game, 29 games of all levels, and the Spectrum has to be in the same state
  after every fiftieth of a second. `test_field.py` compares the fields of 42 days, `test_random.py` the generator.
- **The picture** (`test_picture.py`): every pixel of the field against the canvas of the web, only the man and the planes may differ.
- **The whole machine** (`test_walk.py`, `test_session.py`, `test_keys.py`): by keys only, from the title to the victory and back, with
  every text read from the pixels, on a 48K, a 128K and a Didaktik M; a level at real speed next to the web; the repeat of held keys.
- **Sound** (`test_sound.py`, `test_music.py`): pitch, length and rests of every sound of the web, measured at the speaker and at the chip; every frame of
  every tune, as the chip is told it, against a second player written in Python.
- **Two things at once** (`test_details.py`): a mine in the first and in the last row, a key in the very frame of the explosion, nightfall
  during a warning, the music switched off, and other places where an independent check of the game had found something.
- **Saving** (`test_save.py`): a recorded game of the web is played on up to nineteen Spectrums, one after the other. Each saves the run
  at an awkward moment, in the middle of a step or while the bombs come down, and the next one, just switched on, loads it: every frame
  still has to be that of the web. Also by hand between a 48K, a 128K and a Didaktik M, with damaged tapes and other files on them, and
  with `SPACE` at any moment.
- **The tapes** (`test_rom.py`, `test_stripes.py`, `test_tape.py`): the ROM loads TZX and TAP to the last byte, every edge draws the
  right stripe, a damaged tape and `SPACE` end with a message, the WAV survives noise, a dull cable and a wrong speed.
- **The rest**: rubbish in the memory (`test_memory.py`), the words against those of the web (`test_texts.py`).
- **Two more emulators**: `test_second.py` lets [chips](https://github.com/floooh/chips) load the WAV through EAR, it must show the same
  screens. Its headers `z80 beeper ay38910 mem kbd clk chips_common` (from `chips/`) and `zx` (from `systems/`) go to
  `build/chips/`. `test_page.mjs` does the same with the emulator in the HTML file.
- **Sabotage** (`test_sabotage.py`): breaks the game in a hundred and one places; a test has to notice each of them.

Not tested yet: a real Spectrum, a real tape recorder, and how it all looks on a television.
