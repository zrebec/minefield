; Minefield for the ZX Spectrum - the rules of src/game.ts, src/player.ts and src/airplane.ts, frame for frame.
; Syntax: sjasmplus and tools/zxasm.py. The ROM is asked for nothing but the tape.
; The same date makes the same field as on the web: the generator below is that of zx-kit, bit for bit.
;
; 0x4000 screen   0x8000 program and data   0xE000 the rest

MAP     equ 0xE100              ; 18 rows of 32 cells; two rows above and below are walls
ATTRS   equ 0xE400              ; the colours under the flash of an explosion
FLOOD   equ 0xE700              ; which cells can be reached, one row of walls around
VARS    equ 0xF000
AYCOPY  equ 0xF200              ; what the AY has been told, by register
SONG    equ 0xF300              ; sounds that are made up on the spot
BUFFER  equ 0xEA00              ; what goes onto the tape or comes from it, see `kept`
STACK   equ 0xFD00              ; and above it the jump and the table of the interrupt

; A cell. Whatever is not one of these bits is its kind.
FLAG    equ 7                   ; only the player's own remark, no rule ever asks for it but the one reward
SHOWN   equ 6                   ; a mine that everybody sees
AHEAD   equ 5                   ; it will be seen when the friendly plane has passed; for a solid cell the fourth bit of its kind
SOLID   equ 4
MINE    equ 3                   ; and 0 plain, 1 cluster, 2 beacon
GROUND  equ 0
TRAIL   equ 1
GRAVE   equ 2
GEMS    equ 4                   ; red, cyan, gold, green
FENCE   equ 0x10
ROOF    equ 0x11                ; three shades
EAVE    equ 0x14
BRICK   equ 0x15
SIDE    equ 0x16
WINDOW  equ 0x17
CONCR   equ 0x30
CHIMNEY equ 0x31
MARGIN  equ 0x32                ; around the field: nobody gets there, but it is no obstacle that makes a trap

UP      equ 0
RIGHT   equ 1
DOWN    equ 2
LEFT    equ 3

; The keyboard, see `scan`: eight half-rows, what is down and what was down in this frame or the one before
ROWS    equ VARS+0
kcount  equ VARS+16             ; keys that went down and nobody has asked for yet
kqueue  equ VARS+17             ; eight of them
ticks   equ VARS+25             ; interrupts
seen    equ VARS+26             ; the interrupt that this frame of the game began with
patience equ VARS+27            ; word: frames until something else is shown, the interrupt counts them
lang    equ VARS+29             ; word: the table of the texts
speaker equ VARS+31             ; 0 = there is an AY
quiet   equ VARS+32             ; 1 = no music
page    equ VARS+33
told    equ VARS+34             ; the story, once
seed    equ VARS+35             ; four bytes: the state of the generator
basis   equ VARS+39             ; four bytes: the hash of the date and the level
mulb    equ VARS+43
temp    equ VARS+47
date    equ VARS+51             ; eight digits
daily   equ VARS+59             ; 1 = the field of a date, 0 = any
strip   equ VARS+60             ; bit 4 = no digit but zeros yet

; the speaker, see `sync`
sfxp    equ VARS+61             ; word: the next entry of the effect, 0 = none
sfxq    equ VARS+63             ; three words: effects that wait for their turn
eleft   equ VARS+69             ; frames of this entry
ewidth  equ VARS+70             ; how loud, 0 = a rest
estep   equ VARS+71             ; word: the tone
ephase  equ VARS+73             ; word
dwidth  equ VARS+75             ; the same for the plane
dstep   equ VARS+76
dage    equ VARS+80             ; frames since it is heard
said    equ VARS+81             ; 1 = this frame of the game has already made a sound: the next one has to wait
edge    equ VARS+82             ; colour of the border
bump    equ VARS+83             ; frames without another bump against a wall
lit     equ VARS+84             ; 1 = the whole field is white
nearby  equ VARS+85             ; how many mines the last count found
newlit  equ VARS+86             ; 1 = the mines that have just come down are white
woken   equ VARS+87             ; `runs` before the pause
swept   equ VARS+88             ; 1 = the sound in SONG is the one of D

; one run
RUN     equ VARS+90
level   equ RUN+0               ; 0-9
score   equ RUN+1               ; six decimal digits in three bytes, the highest first
bag     equ RUN+4               ; four counts
esub    equ RUN+8               ; frames of the current second
esec    equ RUN+9               ; word: seconds of the whole run
steps   equ RUN+11              ; words from here
backs   equ RUN+13
flagged equ RUN+15
onmines equ RUN+17
deaths  equ RUN+19
picked  equ RUN+21
bestc   equ RUN+23
RUNSIZE equ 25

; one level
LEVEL   equ VARS+116
start   equ LEVEL+0             ; rows of the two gaps
exit    equ LEVEL+1
terrain equ LEVEL+2             ; 0 grass 1 snow 2 dust
boxes   equ LEVEL+3             ; six buildings: column, row, width, height
nbox    equ LEVEL+27
attempt equ LEVEL+28
lives   equ LEVEL+29
tsub    equ LEVEL+30            ; the time that is left: frames over whole seconds
tsec    equ LEVEL+31            ; word
mines   equ LEVEL+33            ; word: all that ever lay here, less those that went off
combo   equ LEVEL+35            ; word
combot  equ LEVEL+37            ; frames until the chain breaks
night   equ LEVEL+38
cycle   equ LEVEL+39
peek    equ LEVEL+40            ; 1 = all mines are shown until the next step
peeked  equ LEVEL+41
nshown  equ LEVEL+42            ; word: how many mines have been given away
runs    equ LEVEL+44            ; 0 looking around, 1 the clock runs, 2 a pause
phase   equ LEVEL+45            ; 0 playing, 1 exploding, 2 level done, 3 game over
pass    equ LEVEL+46            ; number of the enemy's flights
passf   equ LEVEL+47            ; and of the friendly ones
wait    equ LEVEL+48            ; word: frames until the next enemy
near    equ LEVEL+50            ; 1 = it can be heard coming
cellp   equ LEVEL+51            ; word: the cell of the player
target  equ LEVEL+53            ; word: where the step goes, 0 = out of the field
walk    equ LEVEL+55            ; 0 stands, otherwise frames of the step + 1
face    equ LEVEL+56
buffer  equ LEVEL+57            ; direction + 1 of the step after this one
stride  equ LEVEL+58            ; legs together or apart
enemy   equ LEVEL+59            ; a plane, see PLANE
friend  equ LEVEL+67
fallen  equ LEVEL+75            ; 0 nothing falls, 1 the bombs are on their way, 2 they are falling, 3 all are down
fuse    equ LEVEL+76
load    equ LEVEL+77            ; mines this flight carries
tries   equ LEVEL+78            ; attempts that are left to place them
ndrop   equ LEVEL+79
drops   equ LEVEL+80            ; ten words
dropt   equ LEVEL+100           ; frames of the blinking
droprng equ LEVEL+101
near4   equ LEVEL+105           ; mines next to him and beacons further on, as the detector shows them
far4    equ LEVEL+106
moving  equ LEVEL+107           ; cells painted over by what moves, a count and six words
redo    equ LEVEL+120           ; 1 = something has moved
flash   equ LEVEL+121           ; frames of the explosion
dirty   equ LEVEL+122           ; lines under the field that are out of date
gemkind equ LEVEL+123
LEVELSIZE equ 124

; keys, see `command`
HELD    equ VARS+240
pimm    equ HELD+0              ; direction + 1 that was just pressed
repdir  equ HELD+1              ; the one that is held
repkey  equ HELD+2              ; its place in the keyboard
reptime equ HELD+3
pflag   equ HELD+4              ; 1 = F
pdflag  equ HELD+5              ; direction + 1 with SYMBOL SHIFT
ppause  equ HELD+6
psonar  equ HELD+7
pquit   equ HELD+8
psave   equ HELD+9
HELDSIZE equ 10

table   equ VARS+256            ; the five best: name, score, level, month and day as decimal bytes
ENTRY   equ 9
place   equ table+45            ; word: where the new one goes
rank    equ table+47            ; from here on what the texts may show, see NUMBERS in tools/build.py
rowlev  equ table+48
minute  equ table+49
second  equ table+50
levno   equ table+51
newname equ table+52            ; three characters and how many there are
count   equ table+56            ; word
rows1   equ table+58
total   equ table+59            ; word
digits  equ table+61            ; a value of the statistics being written, 14 characters

PLANE   equ 8                   ; on, x in pixels (word), 25ths of a pixel, 1 = to the right, address of its row (word), colours
P_ON    equ 0
P_X     equ 1
P_PART  equ 3
P_RIGHT equ 4
P_ROW   equ 5
P_INK   equ 7
voices  equ AYCOPY+16           ; three times:
V_ORDER equ 0                   ; word: the place in the order of the patterns
V_READ  equ 2                   ; word: the place in the pattern
V_WAIT  equ 4                   ; rows until the next note
V_LONG  equ 5                   ; rows of a long note
V_SHIFT equ 6                   ; semitones for the whole pattern
V_TOOL  equ 7                   ; word: the instrument
V_FRAME equ 9                   ; word: the place in it
V_NOTE  equ 11                  ; 128 = silence
V_AGE   equ 12                  ; frames, for the sway
V_NEW   equ 13                  ; 1 = a note has begun, see `tune`
VOICE   equ 14
speed   equ voices+42           ; frames in a row of the tune
mtick   equ voices+43
playing equ voices+44
slides  equ voices+48           ; two characters of a sprite between two cells, 16 bytes

SECOND  equ 50
STEP    equ 11                  ; frames of one step
SHIFT   equ 0xFF
ENTER   equ 0x80

        org 0x8000

begin:  di
        ld sp,STACK
        ld hl,VARS
        ld de,VARS+1
        ld bc,0x5FF
        ld (hl),0
        ldir
        ld hl,texts1            ; as on the web it starts in English
        ld (lang),hl
        ld hl,today
        ld de,date
        ld bc,8
        ldir
        call setupint

; ---------------------------------------------------------------- the title
title:  ld a,1
        ld (edge),a             ; the tune keeps to it
        out (0xFE),a
        call silent
        call cls
        ld hl,scene5
        ld de,MAP+4*32
        call scene
        ld a,T_TITLE
        ld b,1
        call line
        ld a,T_KIND
        ld b,3
        call line
        ld b,10
        call rule
        ld b,21
        call rule
        ld a,T_START
        ld b,19
        call line
        ld a,T_OTHER
        ld b,20
        call line
        ld a,T_RIGHTS
        ld b,22
        call line
        ld a,SONG_TITLE
        call song
        xor a
        ld (page),a
.page:  ld b,11
.blank: call clearrow
        inc b
        ld a,b
        cp 18
        jr nz,.blank
        ld a,(page)
        rra
        jr nc,.how
        call best
        jr .shown
.how:   ld b,11
        ld a,T_HOW0
.line:  push af
        push bc
        call line
        pop bc
        pop af
        inc b
        inc a
        cp T_HOW5+1
        jr nz,.line
.shown: call scored
        ld hl,500               ; ten seconds
        jr nz,.wait
        ld hl,0xFFFF            ; nothing else to show: the tune is not disturbed
.wait:  ld (patience),hl
.key:   call tune
        call newkey
        jr nc,.got
        ld hl,(patience)
        ld a,h
        or l
        jr nz,.key
        call scored
        jr z,.shown
        ld hl,page
        inc (hl)
        jr .page
.got:   cp SPACE
        jr z,today1
        cp ENTER
        jr z,today1
        cp C_R
        jr z,anyday
        cp C_I
        jr z,.story
        cp C_M
        jr z,.hush
        cp C_J
        jp z,fetch
        cp C_S
        jr z,.keep
        cp C_L
        jr nz,.key
        ld hl,(lang)
        ld de,texts1
        or a
        sbc hl,de
        ld hl,texts0
        jr z,.other
        ld hl,texts1
.other: ld (lang),hl
        jp title
.hush:  call hush
        jr .key
.story: call story
        jp title
.keep:  call scored
        jr z,.key
        xor a                   ; no run, only the table
        ld (runs),a
        call cls
        call keep
        jp title

; A daily run asks for the date first: a Spectrum does not know what day it is.
today1: call askdate
        jp c,title
        ld a,1
        jr newrun
anyday: ld hl,seed              ; the moment of the key is the seed; `patience` runs under a tune of the speaker too
        ld a,(patience)
        add a,(hl)
        ld (hl),a
        inc hl
        ld a,r
        xor (hl)
        ld (hl),a
        call random
        xor a
newrun: ld (daily),a
        ld hl,RUN
        ld b,RUNSIZE
        call zero
        ld hl,told              ; the story once, and at the start of the run after it the little tune, once too
        ld a,(hl)
        or a
        call z,story
        jr z,.seen
        dec a
        jr nz,.seen
        ld (hl),2
.seen:
        call cls
        xor a
        out (0xFE),a
        ld a,T_SOWING
        ld b,9
        call line
        ld a,SONG_NONE
        call song
        call sow
        jp enter

zero:   ld (hl),0
        inc hl
        djnz zero
        ret

; NZ = there is a score in the table: it is empty as long as its first line is.
scored: ld a,(table+3)
        ld hl,table+4
        or (hl)
        inc hl
        or (hl)
        ret

; The five best runs, rows 11-16
best:   ld a,T_BEST
        ld b,11
        call line
        ld a,T_KEEP
        ld b,12
        call line
        ld hl,table
        ld b,13
.row:   push hl
        pop ix
        ld a,(ix+3)
        or (ix+4)
        or (ix+5)
        jr z,.next
        push hl
        push bc
        ld a,b
        sub 12
        ld (rank),a
        ld a,(ix+6)
        inc a
        ld (rowlev),a
        ld c,2
        ld a,T_RANK
        call print
        ld c,6
        ld d,3
.name:  ld a,(ix+0)
        inc ix
        call letter
        dec d
        jr nz,.name
        push ix
        pop hl
        ld c,10
        ld a,0x47
        ld (glyph.attr+1),a
        call digits6
        ld c,18
        ld a,T_ROWLEVEL
        call print
        ld c,25
        ld a,(ix+4)
        call pair
        ld a,C_MINUS
        call letter
        ld a,(ix+5)
        call pair
        pop bc
        pop hl
.next:  ld de,ENTRY
        add hl,de
        inc b
        ld a,b
        cp 18
        jr nz,.row
        or a
        ret

; Two decimal digits of the byte A at B, C.
pair:   push af
        rrca
        rrca
        rrca
        rrca
        and 15
        call letter
        pop af
        and 15

; One character, then the next column.
letter: call glyph
        inc c
        ret

; Six digits of a score at HL: at least five are written, the first only when it is not zero.
digits6:
        ld a,(hl)
        inc hl
        rrca
        rrca
        rrca
        rrca
        and 15
        jr z,.five
        push hl
        call letter
        pop hl
        jr .rest
.five:  push hl
        ld a,SPACE
        call letter
        pop hl
.rest:  dec hl
        ld a,(hl)
        and 15
        push hl
        call letter
        pop hl
        inc hl
        ld a,(hl)
        push hl
        call pair
        pop hl
        inc hl
        ld a,(hl)
        jr pair

; ---------------------------------------------------------------- the date
; Carry = back to the title.
askdate:
        call silent
        call cls
        ld b,3
        ld a,T_DATE0
.text:  push af
        push bc
        call line
        pop bc
        pop af
        inc a
        ld hl,.rows-T_DATE1
        ld e,a
        ld d,0
        add hl,de
        ld b,(hl)
        cp T_DATE5+1
        jr nz,.text
        ld e,0                  ; the digit that comes next
.show:  call .draw
.key:   push de
        call sync
        call newkey
        pop de
        jr c,.key
        cp SPACE
        scf
        ret z
        cp ENTER
        jr z,.done
        cp 10
        jr nc,.key
        ld c,a
        ld a,(ROWS)             ; CAPS SHIFT and 0 are DELETE
        and 1
        jr z,.digit
        ld a,c
        or a
        jr nz,.key
        ld a,e
        or a
        jr z,.key
        dec e
        jr .show
.digit: ld a,e
        cp 8
        jr z,.key
        ld d,0
        ld hl,date
        add hl,de
        ld (hl),c
        inc e
        ld b,12
        call clearrow
        jr .show
.done:  call valid
        ret nc
        ld a,T_NODAY
        ld b,12
        call line
        ld e,0
        jr .show
.draw:  push de
        ld bc,9*256+11
        ld hl,date
        ld d,0
.each:  ld a,d
        cp e
        ld a,0x47
        jr nz,.plain
        ld a,0xC7
.plain: ld (glyph.attr+1),a
        ld a,(hl)
        inc hl
        push hl
        call letter
        pop hl
        inc d
        ld a,d
        cp 4
        jr z,.dash
        cp 6
        jr z,.dash
        cp 8
        jr nz,.each
        pop de
        ret
.dash:  push hl
        ld a,0x47
        ld (glyph.attr+1),a
        ld a,C_MINUS
        call letter
        pop hl
        jr .each
.rows:  db 6,14,15,18,20,0      ; where the lines after the first one go

; Carry = no such day.
valid:  ld hl,date+4
        call two
        ld c,a                  ; month
        call two
        ld b,a                  ; day
        or a
        jr z,.no
        ld a,c
        dec a
        cp 12
        jr nc,.no
        ld e,a
        ld d,0
        ld hl,.long
        add hl,de
        ld a,(hl)
        cp 28
        jr nz,.length
        ld hl,date+2
        call two
        or a
        jr nz,.year
        ld hl,date              ; 2000 was a leap year, 2100 will not be
        call two
.year:  and 3
        ld a,28
        jr nz,.length
        inc a
.length:
        cp b
        ret
.no:    scf
        ret
.long:  db 31,28,31,30,31,30,31,31,30,31,30,31

; Two digits at HL as a number.
two:    ld a,(hl)
        inc hl
        add a,a
        ld d,a
        add a,a
        add a,a
        add a,d
        add a,(hl)
        inc hl
        ret

; ---------------------------------------------------------------- the story, five cards
story:  ld hl,told
        ld a,(hl)
        or a
        jr nz,.again
        inc (hl)
.again: ld a,1
        ld (edge),a
        out (0xFE),a
        call silent
        xor a
.card:  ld (page),a
        call cls
        ld a,(page)
        add a,a
        ld e,a
        ld d,0
        ld hl,scenes
        add hl,de
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ld de,MAP
        call scene
        ld b,12
        call rule
        ld a,(page)
        add a,T_CHAPTER0
        ld bc,12*256
        call chapter
        ld a,T_SKIP
        ld bc,22*256+2
        call print
        ld a,(page)
        add a,SONG_STORY
        call song
        ld a,(page)
        add a,T_CARD0
        call text
        inc hl                  ; behind the colour
        ld bc,13*256+2
        ld d,6
.type:  push hl
        push de
        push bc
        call sync
        call newkey
        pop bc
        pop de
        pop hl
        jr nc,.all
        dec d
        jr nz,.type
        ld d,6                  ; 120 ms for a letter
        call .letter
        jr z,.typed
        push hl
        push bc
        ld hl,s_click
        call say.now
        pop bc
        pop hl
        jr .type
.all:   call .letter            ; a key: the rest of the card at once
        jr nz,.all
.typed: ld hl,210
.hold:  push hl
        call sync
        call newkey
        pop hl
        jr nc,.next
        dec hl
        ld a,h
        or l
        jr nz,.hold
.next:  ld a,(page)
        inc a
        cp 5
        jp nz,.card
        xor a
        ret
; The next letter at HL, and the caret behind it. Z = there is none.
.letter:
        ld a,(hl)
        inc hl
        inc a
        ret z
        inc a
        jr z,.newline
        dec a
        dec a
        push hl
        ld hl,glyph.attr+1
        ld (hl),0x47
        call letter
        ld a,0x46
        ld (glyph.attr+1),a
        ld a,C_LINE
        call glyph
        pop hl
        ld a,(hl)
        inc a
        ret nz
.wipe:  push hl                 ; behind the last letter
        ld a,SPACE
        call glyph
        pop hl
        xor a
        inc a
        ret
.newline:
        call .wipe
        inc b
        ld c,2
        jr .letter

; Text A over the dashes of row B, two spaces around it. The spaces that would bring it to the middle are not written.
chapter:
        call text
        inc hl
.space: ld a,(hl)
        inc hl
        inc c
        cp SPACE
        jr z,.space
        dec hl
        dec hl
        dec hl
        dec c
        dec c
        dec c
        ld a,0x46
        ld (glyph.attr+1),a
        jp print.next

; Pictures out of runs: how many, which one, colours. HL = the runs, DE = the first cell as if the whole screen were the map.
scene:  ld a,(hl)
        inc hl
        or a
        ret z
        ld b,a
        ld a,(hl)
        inc hl
        ld c,(hl)
        inc hl
        push hl
        ex de,hl                ; HL = cell
        push hl
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        ld de,tiles
        add hl,de
        ex de,hl
        pop hl
.cell:  push bc
        push de
        ld a,c
        call paint
        pop de
        pop bc
        inc hl
        djnz .cell
        ex de,hl
        pop hl
        jr scene

; ---------------------------------------------------------------- the generator of zx-kit
; A level of a daily run begins with the hash of "2026-12-25:L0", everything later with more letters behind it.
; The same for a run without a date just goes on from where the generator is.

; DEHL = the next 32 bits. Changes everything but IX and IY.
random: ld hl,(seed)
        ld de,0x79F5
        add hl,de
        ld (seed),hl
        ld (mulb),hl
        ex de,hl
        ld hl,(seed+2)
        ld bc,0x6D2B
        adc hl,bc
        ld (seed+2),hl
        ld (mulb+2),hl
        ex de,hl                ; DEHL = state
        ld a,l
        or 1
        ld (mulb),a
        ld b,1
        call fold               ; state ^ state >>> 15
        call mul32
        ld (temp),hl            ; t
        ld (temp+2),de
        ld (mulb),hl
        ld (mulb+2),de
        ld a,l
        or 61
        ld (mulb),a
        push hl                 ; t ^ t >>> 7: a byte to the right and a bit to the left
        push de
        xor a
        add hl,hl
        rl e
        rl d
        rla
        ld b,h
        ld c,e
        pop hl
        xor h
        ld h,a
        ld a,l
        xor d
        ld l,a
        ex (sp),hl
        ld a,h
        xor c
        ld h,a
        ld a,l
        xor b
        ld l,a
        pop de
        call mul32
        ld bc,(temp)            ; + t, ^ t
        add hl,bc
        ex de,hl
        ld bc,(temp+2)
        adc hl,bc
        ld a,h
        xor b
        ld h,a
        ld a,l
        xor c
        ld l,a
        ex de,hl
        ld bc,(temp)
        ld a,h
        xor b
        ld h,a
        ld a,l
        xor c
        ld l,a
        ld b,2                  ; t ^ t >>> 14

; DEHL = DEHL xor DEHL >>> 16 - B
fold:   push hl
        push de
        xor a
.bit:   add hl,hl
        rl e
        rl d
        rla
        djnz .bit
        pop hl
        xor l
        ld l,a
        ex (sp),hl
        ld a,l
        xor e
        ld l,a
        ld a,h
        xor d
        ld h,a
        pop de
        ret

; DEHL = DEHL * (mulb), 32 bits. From the highest byte of (mulb) down, so that the sum grows from 8 bits to 32 on its way.
; Unrolled: a field needs up to two thousand random numbers, and somebody waits for it.
mul32:  push de
        exx
        pop de                  ; DE' = the upper half
        exx
        ex de,hl                ; DE = the lower one
        ld bc,(mulb+2)
        xor a
        add a,a
        sla b
        jr nc,.a0
        add a,e
.a0:
        add a,a
        sla b
        jr nc,.a1
        add a,e
.a1:
        add a,a
        sla b
        jr nc,.a2
        add a,e
.a2:
        add a,a
        sla b
        jr nc,.a3
        add a,e
.a3:
        add a,a
        sla b
        jr nc,.a4
        add a,e
.a4:
        add a,a
        sla b
        jr nc,.a5
        add a,e
.a5:
        add a,a
        sla b
        jr nc,.a6
        add a,e
.a6:
        add a,a
        sla b
        jr nc,.a7
        add a,e
.a7:
        ld h,0
        ld l,a
        ld a,c
        add hl,hl
        add a,a
        jr nc,.b0
        add hl,de
.b0:
        add hl,hl
        add a,a
        jr nc,.b1
        add hl,de
.b1:
        add hl,hl
        add a,a
        jr nc,.b2
        add hl,de
.b2:
        add hl,hl
        add a,a
        jr nc,.b3
        add hl,de
.b3:
        add hl,hl
        add a,a
        jr nc,.b4
        add hl,de
.b4:
        add hl,hl
        add a,a
        jr nc,.b5
        add hl,de
.b5:
        add hl,hl
        add a,a
        jr nc,.b6
        add hl,de
.b6:
        add hl,hl
        add a,a
        jr nc,.b7
        add hl,de
.b7:
        ld bc,(mulb)
        exx
        ld a,e
        ld hl,0
        exx
        push bc
        ld c,a
        xor a
        add hl,hl
        rla
        sla b
        jr nc,.c0
        add hl,de
        adc a,c
.c0:
        add hl,hl
        rla
        sla b
        jr nc,.c1
        add hl,de
        adc a,c
.c1:
        add hl,hl
        rla
        sla b
        jr nc,.c2
        add hl,de
        adc a,c
.c2:
        add hl,hl
        rla
        sla b
        jr nc,.c3
        add hl,de
        adc a,c
.c3:
        add hl,hl
        rla
        sla b
        jr nc,.c4
        add hl,de
        adc a,c
.c4:
        add hl,hl
        rla
        sla b
        jr nc,.c5
        add hl,de
        adc a,c
.c5:
        add hl,hl
        rla
        sla b
        jr nc,.c6
        add hl,de
        adc a,c
.c6:
        add hl,hl
        rla
        sla b
        jr nc,.c7
        add hl,de
        adc a,c
.c7:
        exx
        ld l,a
        exx
        pop bc
        ld a,c
        add hl,hl
        exx
        adc hl,hl
        exx
        add a,a
        jr nc,.d0
        add hl,de
        exx
        adc hl,de
        exx
.d0:
        add hl,hl
        exx
        adc hl,hl
        exx
        add a,a
        jr nc,.d1
        add hl,de
        exx
        adc hl,de
        exx
.d1:
        add hl,hl
        exx
        adc hl,hl
        exx
        add a,a
        jr nc,.d2
        add hl,de
        exx
        adc hl,de
        exx
.d2:
        add hl,hl
        exx
        adc hl,hl
        exx
        add a,a
        jr nc,.d3
        add hl,de
        exx
        adc hl,de
        exx
.d3:
        add hl,hl
        exx
        adc hl,hl
        exx
        add a,a
        jr nc,.d4
        add hl,de
        exx
        adc hl,de
        exx
.d4:
        add hl,hl
        exx
        adc hl,hl
        exx
        add a,a
        jr nc,.d5
        add hl,de
        exx
        adc hl,de
        exx
.d5:
        add hl,hl
        exx
        adc hl,hl
        exx
        add a,a
        jr nc,.d6
        add hl,de
        exx
        adc hl,de
        exx
.d6:
        add hl,hl
        exx
        adc hl,hl
        exx
        add a,a
        jr nc,.d7
        add hl,de
        exx
        adc hl,de
        exx
.d7:
        exx
        push hl
        exx
        pop de
        ret

; A = a random number below A: the upper byte of 32 bits times A, exactly.
below:  ld (.n+1),a
        call random
.n:     ld c,0
        push hl
        ld l,e
        xor a
        call .eight
        ld b,a
        rr l                    ; what is lost below the point: can the two lowest bytes still make it whole?
        ld a,l
        add a,c
        ld a,b
        pop hl
        jr nc,.last             ; mostly not
        xor a
        call .eight
        ld l,h
        call .eight
        ld l,e
        call .eight
.last:  ld l,d
.eight: ld b,8
.bit:   rr l
        jr nc,.none
        add a,c
.none:  rra
        djnz .bit
        ret

; HL = a random number below BC.
below16:
        push bc
        call random
        pop bc
        push de
        ex de,hl
        ld hl,0
        call .half
        pop de
.half:  ld a,16
.bit:   srl d
        rr e
        jr nc,.none
        add hl,bc
.none:  rr h
        rr l
        dec a
        jr nz,.bit
        ret

; seed = (seed xor A) * 16777619
stir:   push bc
        push de
        push hl
        ld hl,0x0193
        ld (mulb),hl
        ld h,1
        ld l,0
        ld (mulb+2),hl
        ld hl,(seed)
        xor l
        ld l,a
        ld de,(seed+2)
        call mul32
        ld (seed),hl
        ld (seed+2),de
        pop hl
        pop de
        pop bc
        ret

; basis = the hash of the date and the level
rebase: ld hl,0x9DC5
        ld (seed),hl
        ld hl,0x811C
        ld (seed+2),hl
        ld hl,date
        ld b,4
        call .digits
        ld a,45                 ; -
        call stir
        ld b,2
        call .digits
        ld a,45
        call stir
        ld b,2
        call .digits
        ld a,58                 ; :L
        call stir
        ld a,76
        call stir
        ld a,(level)
        add a,48
        call stir
        ld hl,(seed)
        ld (basis),hl
        ld hl,(seed+2)
        ld (basis+2),hl
        ret
.digits:
        ld a,(hl)
        inc hl
        add a,48
        call stir
        djnz .digits
        ret

; seed = the hash of the basis, the text at DE and the number A
reseed: ld c,a
        ld a,(daily)
        or a
        ret z
        ld hl,(basis)
        ld (seed),hl
        ld hl,(basis+2)
        ld (seed+2),hl
.text:  ld a,(de)
        inc de
        or a
        jr z,.number
        call stir
        jr .text
.number:
        ld a,c
        ld c,0                  ; 1 = a digit has been written
        ld b,100
        call .place
        ld b,10
        call .place
        add a,48
        jp stir
.place: ld d,47
.sub:   inc d
        sub b
        jr nc,.sub
        add a,b
        ld e,a
        ld a,d
        cp 48
        jr nz,.write
        bit 0,c
        jr z,.skip
.write: call stir
        ld c,1
.skip:  ld a,e
        ret

; ---------------------------------------------------------------- the field of a level: buildField and createGame
sow:    ld hl,LEVEL
        ld b,LEVELSIZE
        call zero
        ld a,(daily)
        or a
        call nz,rebase
.again: ld a,(attempt)
        or a
        ld de,w_r
        call nz,reseed
        call build
        ld hl,attempt
        inc (hl)
        call solvable
        jr z,.again             ; the web gives up after 64 and digs a path; for ten years of dates ten were enough
        ld hl,MAP
        ld bc,576
        ld de,0
.count: bit MINE,(hl)
        jr z,.none
        inc de
.none:  inc hl
        dec bc
        ld a,b
        or c
        jr nz,.count
        ld (mines),de
        ld hl,livesof
        call perlevel
        ld (lives),a
        ld hl,600
        ld (tsec),hl
        ld a,DAYLONG
        ld (cycle),a
        ld a,RIGHT
        ld (face),a
        call origin
        ld (cellp),hl
        ret

; HL = cell in row B, column C
cell:   ld a,b
        rrca
        rrca
        rrca
        ld l,a
        and 3
        add a,MAP/256
        ld h,a
        ld a,l
        and 0xE0
        or c
        ld l,a
        ret

; A = byte of the table HL for this level, the last one of four for all that follow
perlevel:
        ld a,(level)
        cp 4
        jr c,.this
        ld a,3
.this:  add a,l
        ld l,a
        jr nc,.near
        inc h
.near:  ld a,(hl)
        ret

build:  ld a,18
        call below
        ld (start),a
        sub 5                   ; the gap on the right is at least six rows away
        jr nc,.above
        xor a
.above: ld d,a                  ; so many rows above are far enough
        ld a,(start)
        ld e,a
        ld a,12
        sub e
        jr nc,.under
        xor a
.under: add a,d
        push de
        call below
        pop de
        cp d
        jr c,.row
        sub d
        add a,e
        add a,6
.row:   ld (exit),a
        ld a,(level)
        or a
        jr z,.grass
        ld a,3
        call below
.grass: ld (terrain),a
        ld hl,MAP-64            ; walls around, bare ground inside
        ld de,MAP-63
        ld bc,704
        ld (hl),MARGIN
        ldir
        ld hl,MAP
        ld de,MAP+1
        ld bc,575
        ld (hl),GROUND
        ldir
        call houses
        call sowmines
        call sowgems
        call stamp
        call traps
        ld hl,first1            ; when the first plane comes, in frames
        jp interval

; --- buildings
houses: xor a
        ld (nbox),a
        ld hl,housemin
        call perlevel
        ld e,a
        ld hl,housemore
        call perlevel
        push de
        call below
        pop de
        add a,e
        ld (count),a            ; how many are wanted
        ld b,a
        ld hl,0
        ld de,60
.tries: add hl,de
        djnz .tries
.try:   push hl
        call .one
        pop hl
        ld a,(count)
        ld b,a
        ld a,(nbox)
        cp b
        ret z
        dec hl
        ld a,h
        or l
        jr nz,.try
        ret
.one:   ld hl,roofmax
        call perlevel
        ld b,a
        ld c,2
        ld a,(nbox)             ; the first one of every other level is big
        or a
        jr nz,.small
        ld a,(level)
        rra
        jr nc,.small
        ld c,4
.small: ld a,b
        sub c
        inc a
        ld b,a
        push bc
        call .size
        pop bc
        push af
        call .size
        pop de                  ; D = width of the roof, A = depth
        ld e,a
        ld a,31
        sub d
        push de
        call below
        pop de
        inc a
        ld c,a                  ; column
        push bc
        push de
        ld a,14
        sub e
        call below
        pop de
        pop bc
        inc a
        ld b,a                  ; row
        ld a,e
        add a,3
        ld e,a                  ; E = the whole height, D the width
        ld a,c                  ; the gaps in the fence stay free
        cp 3
        jr nc,.right
        ld a,(start)
        call .level
        ret c
.right: ld a,c
        add a,d
        cp 30
        jr c,.free
        ld a,(exit)
        call .level
        ret c
.free:  ld a,(nbox)
        ld hl,boxes
        or a
        jr z,.build
.other: push af                 ; at least one free cell between two
        push hl
        ld a,(hl)
        inc hl
        inc hl
        add a,(hl)
        cp c
        jr c,.apart
        dec hl
        dec hl
        ld a,c
        add a,d
        cp (hl)
        jr c,.apart
        inc hl
        ld a,(hl)
        inc hl
        inc hl
        add a,(hl)
        cp b
        jr c,.apart
        dec hl
        dec hl
        ld a,b
        add a,e
        cp (hl)
        jr c,.apart
        pop hl
        pop af
        ret
.apart: pop hl
        inc hl
        inc hl
        inc hl
        inc hl
        pop af
        dec a
        jr nz,.other
.build: ld (hl),c
        inc hl
        ld (hl),b
        inc hl
        ld (hl),d
        inc hl
        ld (hl),e
        ld hl,nbox
        inc (hl)
        jr house
; A number of the range C to C + B - 1
.size:  push bc
        ld a,b
        call below
        pop bc
        add a,c
        ret
; Carry = rows B to B + E - 1 touch two rows around row A
.level: ld l,a
        add a,2
        cp b
        jr c,.away
        ld a,b
        add a,e
        inc a
        cp l
        ccf
        ret
.away:  or a
        ret

; Row B, column C, width D, height E: the roof, then two rows of brick and a row of concrete
house:  call cell
        ld a,e
        ld (rows1),a            ; rows that are left, the last one is concrete
.row:   push hl
        push bc
        push de
        ld e,0                  ; column of the house
.cell:  call .part
        ld (hl),a
        inc hl
        inc c
        inc e
        ld a,e
        cp d
        jr nz,.cell
        pop de
        pop bc
        pop hl
        push de
        ld de,32
        add hl,de
        pop de
        inc b
        ld a,(rows1)
        dec a
        ld (rows1),a
        jr nz,.row
        ld a,d                  ; a chimney on roofs of at least 4 x 3
        cp 4
        ret c
        ld a,e
        cp 6
        ret c
        ld a,b
        sub e
        inc a
        ld b,a
        ld a,c
        add a,d
        dec a
        dec a
        ld c,a
        call cell
        ld (hl),CHIMNEY
        ret
.part:  ld a,(rows1)
        cp 1
        ld a,CONCR
        ret z
        ld a,(rows1)
        cp 4
        jr c,.wall
        ld a,EAVE
        ret z
        ld a,b                  ; shades of the roof: 5 * column xor 7 * row, three bits of it
        add a,a
        add a,a
        add a,a
        sub b
        push bc
        ld b,a
        ld a,c
        add a,a
        add a,a
        add a,c
        xor b
        pop bc
        and 7                   ; 0-4 the middle one, 5 and 6 the light one, 7 the dark one
        sub 3
        jr nc,.shade
        xor a
.shade: srl a
        add a,ROOF
        ret
.wall:  ld a,e
        or a
        ld a,SIDE
        ret z
        ld a,e
        inc a
        cp d
        ld a,SIDE
        ret z
        ld a,(rows1)
        cp 3
        jr nz,.brick
        ld a,d
        cp 4
        jr c,.brick
        ld a,e                  ; a window in every third column
.third: sub 3
        jr nc,.third
        cp 0xFE
        ld a,WINDOW
        ret z
.brick: ld a,BRICK
        ret

; --- mines
; Row B, column C: carry = no mine may lie here. HL = the cell.
hostable:
        ld a,c
        dec a
        cp 30
        ccf
        ret c
        ld a,c
        cp 1
        ld a,(start)
        jr z,.gap
        ld a,c
        cp 30
        jr nz,.ground
        ld a,(exit)
.gap:   sub b
        inc a
        cp 3
        ret c
.ground:
        call cell
        ld a,(hl)
        or a
        ret z
        scf
        ret

sowmines:
        ld hl,0                 ; cells where one could lie
        ld b,17
.row:   ld c,30
.cell:  push hl
        call hostable
        pop hl
        jr c,.no
        inc hl
.no:    dec c
        jr nz,.cell
        dec b
        jp p,.row
        ex de,hl
        ld hl,density
        call perlevel
        ld b,a
        ld hl,50                ; rounded to whole mines
.times: add hl,de
        djnz .times
        ld de,100
        ld b,0
.div:   or a
        sbc hl,de
        jr c,.count
        inc b
        jr .div
.count: ld a,b
        or a
        jr nz,.some
        inc a
.some:  ld (count),a
        ld b,a
        ld hl,0
        ld de,20
.tries: add hl,de
        djnz .tries
.try:   push hl
        call random             ; column: five upper bits
        ld a,d
        rrca
        rrca
        rrca
        and 31
        push af
        ld a,18
        call below
        ld b,a
        pop af
        ld c,a
        call hostable
        jr c,.next
        push hl
        call minekind
        pop hl
        ld (hl),a
        ld hl,count
        dec (hl)
        jr nz,.next
        pop hl
        ret
.next:  pop hl
        dec hl
        ld a,h
        or l
        jr nz,.try
        ret

; A = a mine: of a cluster 15 % from the second level on, a beacon 12 % from the third
minekind:
        call random
        ld bc,CLUSTER1          ; upper and lower half of 0.15 * 2^32
        ld (temp),bc
        ld bc,CLUSTER0
        ld a,(level)
        or a
        ld a,8
        ret z
        call .under
        ld a,9
        ret c
        ld a,(level)
        cp 2
        ld a,8
        ret c
        ld bc,BEACON1
        ld (temp),bc
        ld bc,BEACON0
        call .under
        ld a,10
        ret c
        ld a,8
        ret
; Carry = DEHL is less than (temp), BC
.under: push hl
        or a
        sbc hl,bc
        ex de,hl
        push hl
        ld bc,(temp)
        sbc hl,bc
        pop hl
        ex de,hl
        pop hl
        ret

; --- gems: three red, six cyan, a gold one, two green
sowgems:
        ld ix,gemorder
        ld b,240
.try:   push bc
        ld a,29
        call below
        inc a
        inc a
        push af
        ld a,18
        call below
        ld b,a
        pop af
        ld c,a
        call cell
        ld a,(hl)
        or a
        jr nz,.next
        ld a,c
        cp 4
        jr nc,.free
        ld a,(start)
        sub b
        add a,3
        cp 7
        jr c,.next
.free:  ld a,(ix+0)
        ld (hl),a
        inc ix
        ld a,(ix+0)
        or a
        jr nz,.next
        pop bc
        ret
.next:  pop bc
        djnz .try
        ret

; --- the fence with its two gaps
stamp:  ld hl,MAP
        ld de,31
        ld b,18
.row:   ld (hl),FENCE
        add hl,de
        ld (hl),FENCE
        inc hl
        djnz .row
        ld a,(exit)
        ld b,a
        ld c,31
        call cell
        ld (hl),GROUND
        call origin
        ld (hl),TRAIL
        ret

; HL = the cell where every life begins
origin: ld a,(start)
        ld b,a
        ld c,0
        jp cell

; --- two mines on both sides of a cell next to a wall would be a trap: one of them goes
traps:  xor a
        ld (temp),a
        ld a,(nbox)             ; in the order of the web: one building after the other, then the fence
        or a
        jr z,.fences
        ld ix,boxes
.box:   push af
        ld c,(ix+0)
        ld b,(ix+1)
        call cell
        ld b,(ix+3)
.row:   push bc
        push hl
        ld b,(ix+2)
.cell:  call .at
        inc hl
        djnz .cell
        pop hl
        ld de,32
        add hl,de
        pop bc
        djnz .row
        ld de,4
        add ix,de
        pop af
        dec a
        jr nz,.box
.fences:
        ld hl,MAP
        ld b,18
.post:  bit SOLID,(hl)
        call nz,.at
        ld de,31
        add hl,de
        bit SOLID,(hl)
        call nz,.at
        inc hl
        djnz .post
        ld a,(temp)
        or a
        jr nz,traps
        ret
; The four cells around the solid one at HL, in the order right, left, below, above
.at:    push hl
        inc hl
        ld de,32
        call .pair
        dec hl
        dec hl
        call .pair
        inc hl
        add hl,de
        ld de,1
        call .pair
        ld de,-64
        add hl,de
        ld de,1
        call .pair
        pop hl
        ret
; HL = a cell he may stand on: are there mines at HL + DE and HL - DE? The first one goes.
.pair:  ld a,(hl)
        and 0x18
        ret nz
        push hl
        or a
        sbc hl,de
        bit MINE,(hl)
        jr z,.safe
        add hl,de
        add hl,de
        bit MINE,(hl)
        jr z,.safe
        ld (hl),GROUND
        ld a,1
        ld (temp),a
.safe:  pop hl
        ret

; wait = frames until a plane: HL = a table for this level of the least and how many more there may be
interval:
        ld a,(level)
        cp 4
        jr c,.this
        ld a,3
.this:  add a,a
        add a,a
        ld e,a
        ld d,0
        add hl,de
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        ld c,(hl)
        inc hl
        ld b,(hl)
        push de
        call below16
        pop de
        add hl,de
        inc hl
        ld (wait),hl
        ret

; Can the other side be reached? NZ = yes. It goes to the right first, so that is mostly known soon.
solvable:
        ld hl,FLOOD-32
        ld de,FLOOD-31
        ld bc,639
        ld (hl),1
        ldir
        ld hl,MAP
        ld de,FLOOD
        ld b,64                 ; 64 cells and twice 256
        call .copy
        ld b,0
        call .copy
        ld b,0
        call .copy
        call origin
        ld a,h
        add a,FLOOD/256-MAP/256
        ld h,a
        ld (.back+1),sp
        ld de,0
        push de
        ld (hl),1
        push hl
        ld c,1
.next:  pop hl
        ld a,h
        or a
        jr z,.back              ; Z = no
        ld de,-32
        add hl,de
        ld a,(hl)
        or a
        jr nz,.down
        ld (hl),c
        push hl
.down:  ld de,64
        add hl,de
        ld a,(hl)
        or a
        jr nz,.left
        ld (hl),c
        push hl
.left:  ld de,-33
        add hl,de
        ld a,(hl)
        or a
        jr nz,.right
        ld (hl),c
        push hl
.right: inc hl
        inc hl
        ld a,(hl)
        or a
        jr nz,.next
        ld (hl),c
        push hl
        ld a,l
        and 31
        cp 31
        jr nz,.next
        or a                    ; the last column has only one gap
.back:  ld sp,0
        ret
.copy:  ld a,(hl)
        inc hl
        and 0x18
        ld (de),a
        inc de
        djnz .copy
        ret

; ---------------------------------------------------------------- a level
enter:  xor a
        ld (newlit),a
        call arrive
        ld hl,told              ; the little tune, where no other one plays
        ld a,(hl)
        cp 2
        jr nz,main
        inc (hl)
        ld hl,s_jingle
        call tuned
        call z,say
        jr main

arrive: xor a
        ld (edge),a
        out (0xFE),a
        call silent
        ld hl,HELD
        ld b,HELDSIZE
        call zero
        ld a,(terrain)
        ld e,a
        add a,a
        add a,e
        ld e,a
        ld d,0
        ld hl,lands
        add hl,de
        ld (land),hl
        ld a,(terrain)
        add a,SONG_FIELD
        call song
        call around
        call field
        ld a,0xFF
        ld (dirty),a
        ld (redo),a
        jp hudall

; One round is one fiftieth of a second: show what the last one did, then the rules, and the rest is for the speaker.
main:   call draw
        call hud
        xor a
        ld (said),a
        ld a,(bump)
        or a
        jr z,.quiet
        dec a
        ld (bump),a
.quiet: call step
.rules: ld a,(phase)
        cp 2
        jp z,finished
        cp 3
        jp z,over
        call drone
        call sync
        jr main

step:   call command
        ld a,(phase)
        or a
        jp nz,exploding
        ld a,(psonar)
        or a
        call nz,sonar
        ld a,(runs)
        dec a
        jr z,running
        dec a
        jp z,paused
        call heading            ; he looks around: nothing moves and no time is taken until the first step
        or a
        jr z,.flags
        ld hl,runs
        inc (hl)
        ld hl,dirty
        set 2,(hl)
        call walkoff
.flags: ld hl,ppause            ; the help can be read before the first step, too
        ld a,(hl)
        ld (hl),0
        or a
        jp z,flags
        call pause
        jp pausepage

; H: nothing moves until the next H. Then it goes on as it was before.
pause:  ld hl,runs
        ld a,(hl)
        ld (woken),a
        ld (hl),2
        xor a
        ld (page),a
        ld (pquit),a
        ld (psave),a
        ld hl,s_pause
        jp answer

; A = direction + 1 that the player wants
walkoff:
        push af
        ld a,(peek)
        or a
        call nz,unpeek
        pop af
        dec a
        jp move

running:
        ld hl,esub              ; the time of the run
        inc (hl)
        ld a,(hl)
        cp SECOND
        jr nz,.left
        ld (hl),0
        ld hl,esec
        call more
.left:  ld hl,(tsec)            ; and what is left of it. A mine in the last frame of all: the end comes after the explosion.
        ld a,(tsub)
        or h
        or l
        jr z,.last
        ld hl,tsub
        ld a,(hl)
        dec (hl)
        or a
        jr nz,.last
        ld (hl),SECOND-1
        ld hl,(tsec)
        dec hl
        ld (tsec),hl
        ld hl,dirty
        set 6,(hl)
.last:  ld hl,(tsec)
        ld a,(tsub)
        or h
        or l
        jr nz,.time
        ld a,3
        ld (phase),a
.time:  ld hl,ppause
        ld a,(hl)
        ld (hl),0
        or a
        call nz,pause
.combo: ld hl,combot
        ld a,(hl)
        or a
        jr z,.drops
        dec (hl)
        jr nz,.drops
        ld hl,0
        ld (combo),hl
        ld hl,dirty
        set 2,(hl)
.drops: ld a,(dropt)
        or a
        call nz,blinking
        call stepping
        call heading
        or a
        call nz,walkoff
        call flags
        call planes
        ld a,(runs)
        cp 2
        ret nz
        ld a,(phase)
        or a
        jp z,pausepage
        ld a,1                  ; H and a mine in the same frame: the explosion comes first
        ld (runs),a
        ld (ppause),a
        ret

; HL = a word that counts
more:   inc (hl)
        ret nz
        inc hl
        inc (hl)
        ret

; --- a pause with three pages of help
paused: ld hl,ppause
        ld a,(hl)
        ld (hl),0
        or a
        jr nz,.on
        call heading
        or a
        jr z,.quit
        dec a
        dec a                   ; right and down the next page, left and up the one before
        cp 2
        ld a,1
        jr c,.leaf
        ld a,2
.leaf:  ld hl,page
        add a,(hl)
        cp 3
        jr c,.fits
        sub 3
.fits:  ld (hl),a
        call pausepage
.quit:  xor a
        ld (pflag),a
        ld (pdflag),a
        ld hl,psave
        cp (hl)
        ld (hl),a
        jr nz,.keep
        ld a,(pquit)
        or a
        ret z
        pop hl                  ; X: nobody wants this run any more. But the points of a daily run count.
        ld hl,(score)
        ld a,(score+2)
        or h
        or l
        jp z,title
        ld a,(daily)
        or a
        jp z,title
        jp over
.keep:  call keep
        jr pausepage
.on:    ld a,(woken)
        ld (runs),a
        ld hl,s_resume
        call answer
        call field
        ld a,1
        ld (redo),a
        jr present

pausepage:
        call blackout
        ld a,T_PAUSED
        ld b,1
        call line
        ld a,(page)
        add a,T_PAGE0
        ld b,3
        call line
        ld a,(page)
        ld e,a
        ld d,0
        ld hl,leaves
        add hl,de
        ld a,(hl)
        inc hl
        ld c,(hl)
        ld b,5
.line:  push af
        push bc
        call line
        pop bc
        pop af
        inc b
        inc a
        cp c
        jr nz,.line
        ld a,T_LEAF
        ld b,16
        call line
        ld a,T_KEEP
        ld b,17
        call line

; What a whole screen took is not caught up with: the pause has no clock.
present:
        ld a,(ticks)
        ld (seen),a
        ret
leaves: db T_HELP0_0,T_HELP1_0,T_HELP2_0,T_KEEP

; --- the explosion: three flashes, then back to the start with one life less
exploding:
        ld hl,flash
        dec (hl)
        ld a,(hl)
        jr z,.over
        cp 15
        jr nz,.light
        ld (redo),a
.light: call blinks             ; bright in every other tenth of a second
        ret nz
        bit 0,b
        jp nz,dark
        jp bright
.over:  call dark
        ld hl,lives
        dec (hl)
        ld a,(hl)
        or a
        ld hl,phase
        ld (hl),0
        jr nz,.again
        ld (hl),3
.again: call origin
        ld (cellp),hl
        xor a
        ld (walk),a
        ld (buffer),a
        ld (stride),a
        ld (combot),a
        ld hl,0
        ld (combo),hl
        inc a
        ld (redo),a
        ld a,RIGHT
        ld (face),a
        ld a,DAYLONG
        ld (cycle),a
        ld a,(night)
        or a
        ld a,0
        ld (night),a
        call nz,dusk
        ld hl,dirty
        ld a,(hl)
        or 0x94                 ; combo, day, lives
        ld (hl),a
        jp around

; A = frames that are left. Z = the light changes now, B = how many tenths of a second are left besides this one.
blinks: ld b,0
.tenth: sub 5
        jr c,.rest
        inc b
        jr .tenth
.rest:  add a,5
        cp 4
        ret

bright: ld hl,0x5800
        ld de,ATTRS
        ld bc,576
        ldir
        ld hl,0x5800
        ld de,0x5801
        ld bc,575
        ld (hl),0x7F
        ldir
        ld a,1
        ld (lit),a
        ld a,7
        ld (edge),a
        out (0xFE),a
        ret
dark:   ld a,(lit)
        or a
        ret z
        ld hl,ATTRS
        ld de,0x5800
        ld bc,576
        ldir
        xor a
        ld (lit),a
        ld (edge),a
        out (0xFE),a
        ret

; ---------------------------------------------------------------- walking: src/player.ts
; A = direction 0-3
move:   ld b,a
        ld a,(phase)
        or a
        ret nz
        ld a,(walk)
        or a
        jr z,.free
        ld a,b                  ; a step is on its way: this one comes after it, the last wish counts
        inc a
        ld (buffer),a
        ret
.free:  ld a,b
        ld (face),a
        ld hl,redo
        ld (hl),1
        call ahead
        jr c,.edge
        bit SOLID,(hl)
        jr nz,blocked
.go:    ld (target),hl
        ld a,1
        ld (walk),a
        dec a
        ld (stride),a
        ret
.edge:  ld hl,0                 ; to the right there is only one way out of the field, and it is the way home
        ld a,(face)
        cp RIGHT
        jr z,.go
blocked:
        ld a,(bump)
        or a
        ret nz
        ld a,13                 ; a quarter of a second without another one
        ld (bump),a
        ld a,(sfxp+1)           ; it waits for what sounds just now, that is more important
        ld hl,said
        or (hl)
        ld (hl),a
        ld hl,s_blocked
        jp say

; HL = the cell in direction A from him. Carry = there is none, at the left or at the right.
ahead:  ld hl,(cellp)
        cp RIGHT
        jr z,.right
        cp LEFT
        jr z,.left
        ld de,32
        or a
        jr nz,.down
        ld de,-32
.down:  add hl,de
        or a
        ret
.right: inc hl
        ld a,l
        and 31
        ret nz
        scf
        ret
.left:  ld a,l
        and 31
        scf
        ret z
        dec hl
        or a
        ret

; One frame of a step, and then perhaps the next step
stepping:
        ld a,(walk)
        or a
        jr z,.next
        inc a
        ld (walk),a
        ld e,a
        ld a,1
        ld (redo),a
        ld d,0
        ld hl,strides-1
        add hl,de
        ld a,(hl)
        ld (stride),a
        ld a,e
        cp STEP+1
        ret nz
        xor a
        ld (walk),a
        call commit
.next:  ld hl,buffer
        ld a,(hl)
        or a
        ret z
        ld b,a
        ld a,(phase)
        or a
        ret nz
        ld (hl),a
        ld a,b
        dec a
        jp move
strides: db 0,0,0,1,1,1,0,0,0,1,1,1

; He has arrived.
commit: ld hl,steps
        call more
        ld hl,(target)
        ld a,h
        or a
        jr nz,.inside
        ld (buffer),a
        ld a,2                  ; the other side
        ld (phase),a
        ret
.inside:
        ld a,(hl)
        bit MINE,a
        jp nz,boom
        ld (cellp),hl
        and 7                   ; ground, trail, grave or a gem
        ld b,a
        cp GEMS
        jr c,.plain
        ld hl,bag               ; a full bag: the gem stays, and with it the cell
        ld a,(hl)
        inc hl
        add a,(hl)
        inc hl
        add a,(hl)
        inc hl
        add a,(hl)
        cp 32
        jp nc,.warn
        ld a,b
        jr .claim
.plain: or a
        jr z,.claim
        ld hl,backs
        call more
        jr .walked
.claim: ld (gemkind),a
        ld hl,(cellp)
        ld a,(hl)
        and 1<<FLAG
        or TRAIL
        ld (hl),a
        ld hl,combo
        call more
        ld hl,(combo)
        ld de,(bestc)
        or a
        sbc hl,de
        jr c,.nobest
        add hl,de
        ld (bestc),hl
.nobest:
        ld a,125                ; two and a half seconds for the next one
        ld (combot),a
        ld hl,dirty
        ld a,(hl)
        or 0x16                 ; score, combo, day
        ld (hl),a
        call chain
        ld e,a
        ld a,(level)            ; points: a row for each of six levels, a column for each link of the chain
        cp 5
        jr c,.level
        ld a,5
.level: ld b,a
        add a,a
        add a,a
        add a,b
        add a,a
        add a,b
        add a,e
        ld e,a
        ld d,0
        ld hl,points
        add hl,de
        ld e,(hl)
        call reward
        ld hl,cycle
        dec (hl)
        jr nz,.day
        ld a,(night)
        xor 1
        ld (night),a
        ld (hl),DAYLONG
        jr z,.dusk
        ld (hl),NIGHTLONG
.dusk:  call dusk
.day:   ld a,(gemkind)
        or a
        jp nz,treasure
.walked:
        call around
        ld a,(nearby)
        or a
        jr nz,.warned
.foot:  ld a,(near)             ; a plane is louder than his feet
        ld hl,enemy+P_ON
        or (hl)
        ld hl,friend+P_ON
        or (hl)
        ret nz
        ld hl,(sfxp)            ; and the little tune at the start gives way
        ld a,h
        or a
        jr z,.steps
        ld de,s_jingle
        sbc hl,de
        ret c
        ld de,JINGLELONG
        sbc hl,de
        ret nc
.steps: ld a,(terrain)
        ld hl,footsteps
        jp sayone
.warn:  call around
        ld a,(nearby)
        or a
        ret z
.warned:
        ld a,(nearby)
        or a
        ret z
        dec a
        ld hl,warnings
        call effect
        ld a,(said)
        or a
        jp z,say
        ld a,(sfxp+1)           ; it goes before an answer to E, G or D from the same frame
        cp SONG/256
        jp nz,say
        push hl
        ld hl,sfxp+5
        ld de,sfxp+7
        ld bc,6
        lddr
        pop hl
        ld (sfxp),hl
        ret

; A = min(links of the chain - 1, 10)
chain:  ld hl,(combo)
        dec hl
        ld a,h
        or a
        ld a,l
        jr nz,.most
        cp 10
        ret c
.most:  ld a,10
        ret

; Points: DE as decimal digits
reward: ld a,(score+2)
        add a,e
        daa
        ld (score+2),a
        ld a,(score+1)
        adc a,d
        daa
        ld (score+1),a
        ld a,(score)
        adc a,0
        daa
        ld (score),a
        ld hl,dirty
        set 1,(hl)
        ret

; A gem of the kind in `gemkind`
treasure:
        ld hl,picked
        call more
        ld a,(gemkind)
        sub GEMS
        ld e,a
        ld d,0
        ld hl,bag
        add hl,de
        inc (hl)
        ld hl,gemtime           ; more time
        add hl,de
        ld e,(hl)
        ld hl,(tsec)
        add hl,de
        ld (tsec),hl
        ld hl,dirty
        ld a,(hl)
        or 0x62                 ; score, bag, time
        ld (hl),a
        call chain              ; 1000 and a tenth of it for each link
        add a,0x10
        cp 0x1A
        jr nz,.points
        ld a,0x20
.points:
        ld d,a
        ld e,0
        call reward
        call chain
        cp 9
        jr c,.sound
        ld a,8
.sound: ld hl,chimes
        call sayone
        call around             ; the warning does not wait for the fanfare
        call commit.warned
        ld a,(gemkind)
        cp GEMS+2
        jr c,.pair
        jr nz,.green
        ld de,0x5000            ; gold
        jp reward
.green: ld hl,bag+3
        ld a,(hl)
        cp 2
        ret c
        push hl
        call scouting
        pop hl
        ret c
        dec (hl)
        dec (hl)
        ret
.pair:  cp GEMS
        ld hl,bag+1
        jr nz,.cyan
        dec hl
        ld a,(hl)
        cp 2
        ret c
        dec (hl)
        dec (hl)
        ld hl,lives
        inc (hl)
        ld hl,dirty
        set 7,(hl)
        ld hl,s_life
        jp say
.cyan:  ld a,(hl)
        cp 3
        ret c
        push hl
        call giveaway
        pop hl
        ret c
        dec (hl)
        dec (hl)
        dec (hl)
        ld hl,s_reveal
        jp say

; One mine that is neither seen nor flagged is seen from now on. Carry = there is none.
giveaway:
        ld de,0
        call .count
        ld a,b
        or c
        scf
        ret z
        push bc
        ld a,(nshown)
        ld de,w_reveal
        call reseed
        pop bc
        call below16
        inc hl
        ex de,hl
        call .count             ; DE = its number, counted from one
        set SHOWN,(hl)
        call touch
        ld hl,nshown
        call more
        or a
        ret
; BC = how many there are; HL = the one with the number DE
.count: ld hl,MAP
        ld bc,0
.next:  ld a,(hl)
        and 0xC8                ; a mine without flag or fame
        cp 8
        jr nz,.no
        inc bc
        ld a,b
        cp d
        jr nz,.no
        ld a,c
        cp e
        ret z
.no:    inc hl
        ld a,h
        cp MAP/256+2
        jr c,.next
        ld a,l
        cp 0x40
        jr c,.next
        ret

; He stands on a mine. HL = its cell, A = the mine
boom:   ld (cellp),hl
        ld b,a
        ld de,1                 ; so many mines less
        and 3
        dec a
        jr nz,.single
        push hl                 ; a cluster takes its eight neighbours along
        ld bc,-33
        add hl,bc
        ld b,3
.row:   push bc
        ld b,3
.cell:  ld a,(hl)
        bit SOLID,a
        jr nz,.solid            ; at the edge of the field there is nothing to paint
        bit MINE,a
        jr z,.scorch
        ld (hl),GRAVE
        inc de                  ; the one in the middle comes last and is counted already
        jr .next
.scorch:
        and 7
        jr z,.trail
        cp GEMS
        jr c,.next
.trail: ld a,(hl)
        and 1<<FLAG
        or TRAIL
        ld (hl),a
.next:  push hl
        push de
        push bc
        call touch
        pop bc
        pop de
        pop hl
.solid: inc hl
        djnz .cell
        ld bc,29
        add hl,bc
        pop bc
        djnz .row
        pop hl
        dec de
.single:
        ld (hl),GRAVE
        ld hl,(mines)
        or a
        sbc hl,de
        ld (mines),hl
        ld hl,deaths
        call more
        xor a
        ld (buffer),a
        inc a
        ld (phase),a
        ld (redo),a
        ld a,30                 ; 600 ms
        ld (flash),a
        ld hl,dirty
        ld a,(hl)
        or 0x09                 ; the detector and the count of mines
        ld (hl),a
        ld hl,s_boom
        call say
        call around
        call draw
        jp bright

; near4 = mines on the four cells next to him, far4 = beacons two cells away, nearby = both, at most eight
around: ld ix,(cellp)
        ld b,0
        bit MINE,(ix-1)
        jr z,.right
        inc b
.right: bit MINE,(ix+1)
        jr z,.up
        inc b
.up:    bit MINE,(ix-32)
        jr z,.down
        inc b
.down:  bit MINE,(ix+32)
        jr z,.far
        inc b
.far:   ld c,0
        ld a,(ix-64)
        call .beacon
        ld a,(ix+64)
        call .beacon
        ld a,ixl
        and 31
        push af
        ld a,(ix-2)             ; at the left end of a row these two would be cells of other rows
        call nz,.beacon
        pop af
        cp 31
        ld a,(ix+2)
        call nz,.beacon
        ld hl,near4
        ld a,(hl)
        cp b
        jr nz,.new
        ld a,(far4)
        cp c
        jr z,.same
.new:   ld (hl),b
        inc hl
        ld (hl),c
        ld hl,dirty
        set 0,(hl)
.same:  ld a,b
        add a,c
        ld (nearby),a
        ret
.beacon:
        and 0x1B
        cp 10
        ret nz
        inc c
        ret

; --- flags: F puts one ahead of him or takes it away, SYMBOL SHIFT and a direction does it there
flags:  ld hl,pflag
        ld a,(hl)
        ld (hl),0
        or a
        ld a,(face)
        call nz,flagit
        ld hl,pdflag
        ld a,(hl)
        ld (hl),0
        or a
        ret z
        dec a
flagit: ld c,a
        ld a,(phase)
        ld hl,walk
        or (hl)
        ret nz
        ld a,c
        call ahead
        ret c
        ld a,(hl)
        bit FLAG,a
        jr nz,.away
        bit SOLID,a
        ret nz
        and 0x0F
        cp GRAVE
        ret z
        set FLAG,(hl)
        push bc
        push hl
        bit MINE,a
        ld hl,onmines
        call nz,more
        ld hl,flagged
        call more
        pop hl
        call touch
        pop bc
        ld a,c
        ld hl,flagsounds
        call effect
        jp answer
.away:  res FLAG,(hl)
        call touch
        ld hl,s_unflag
        jp answer

; ---------------------------------------------------------------- planes: src/airplane.ts
planes: ld hl,(wait)
        ld a,h
        or l
        jr z,.now
        dec hl
        ld (wait),hl
.now:   ld a,(enemy+P_ON)
        or a
        jr nz,.flies
        ld a,(phase)
        or a
        jr nz,.flies
        ld de,251               ; five seconds before it comes it is heard
        sbc hl,de
        jr nc,.flies
        ld a,(near)
        or a
        jr nz,.heard
        inc a
        ld (near),a
        ld (dage),a
.heard: ld hl,(wait)
        ld a,h
        or l
        call z,launch
.flies: ld ix,enemy
        ld a,(ix+P_ON)
        or a
        jr z,.friend
        call fly
        jr c,.gone
        ld a,(fallen)
        or a
        jr nz,.bombs
        ld l,(ix+P_X)           ; past the middle: a second later the mines are down
        ld h,(ix+P_X+1)
        ld de,128
        add hl,de
        ld a,h
        cp (ix+P_RIGHT)
        jr nz,.friend
        ld a,1
        ld (fallen),a
        ld a,SECOND
        ld (fuse),a
.bombs: ld a,(fallen)
        dec a
        jr z,.fuse
        dec a
        call z,dropone
        jr .friend
.fuse:  ld hl,fuse
        dec (hl)
        call z,bomb
        jr .friend
.gone:  ld a,(fallen)           ; whatever has not been placed yet
        cp 2
        jr nz,.empty
        call dropone
        jr .gone
.empty: xor a
        ld (enemy+P_ON),a
        ld hl,dirty
        set 6,(hl)
        ld a,(pass)
        ld de,w_next
        call reseed
        ld hl,later
        call interval
        ld hl,pass
        inc (hl)
.friend:
        ld ix,friend
        ld a,(ix+P_ON)
        or a
        ret z
        call fly
        jr c,.home
        call unveil
        ret
.home:  ld (ix+P_ON),0
        ld hl,dirty
        set 6,(hl)
        ret

; 1.92 pixels in a frame. Carry = it is out of sight.
fly:    ld a,1
        ld (redo),a
        ld l,(ix+P_X)
        ld h,(ix+P_X+1)
        ld de,1
        ld a,(ix+P_PART)
        add a,23
        cp 25
        jr c,.slow
        sub 25
        inc e
.slow:  ld (ix+P_PART),a
        bit 0,(ix+P_RIGHT)
        jr z,.left
        add hl,de
        call .keep
        ld de,272
        bit 7,h
        ret nz                  ; still left of the field, and no carry
        sbc hl,de
        ccf
        ret
.left:  or a
        sbc hl,de
        call .keep
        ld de,16
        add hl,de
        ld a,h
        rla
        ret
.keep:  ld (ix+P_X),l
        ld (ix+P_X+1),h
        or a
        ret

; IX = a plane: direction and row, the first two numbers of its generator
board:  call random
        ld a,d
        rlca                    ; the chance of a half: below it to the right
        ccf
        ld a,0
        rla
        ld (ix+P_RIGHT),a
        ld a,14
        call below
        inc a
        ld b,a
        ld c,0
        call cell
        ld (ix+P_ROW),l
        ld (ix+P_ROW+1),h
        ld (ix+P_ON),1
        ld hl,-8
        ld a,(ix+P_RIGHT)
        dec a
        jr z,.right
        ld hl,264
        ld a,24
.right: ld (ix+P_PART),a
        ld (ix+P_X),l
        ld (ix+P_X+1),h
        ld hl,dirty
        set 6,(hl)
        xor a
        ld (dage),a
        ret

launch: ld a,(pass)
        ld de,w_pass
        call reseed
        ld ix,enemy
        ld (ix+P_INK),0x42
        call board
        ld hl,droplarge
        call perlevel
        call below
        push af
        ld hl,dropleast
        call perlevel
        ld b,a
        pop af
        add a,b
        ld (load),a
        xor a
        ld (near),a
        ld (fallen),a
        ret

; A friend. Every mine in its row is given away, and seen as soon as it has flown over it. Carry = one is flying already.
scouting:
        ld a,(friend+P_ON)
        or a
        scf
        ret nz
        ld a,(passf)
        ld de,w_friendly
        call reseed
        ld hl,passf
        inc (hl)
        ld ix,friend
        ld (ix+P_INK),0x47
        call board
        ld l,(ix+P_ROW)
        ld h,(ix+P_ROW+1)
        ld b,32
.cell:  bit SHOWN,(hl)
        jr nz,.next
        bit MINE,(hl)
        jr z,.next
        set SHOWN,(hl)
        set AHEAD,(hl)
        push hl
        ld hl,nshown
        call more
        pop hl
.next:  inc hl
        djnz .cell
        ld hl,s_reveal
        call say
        or a
        ret

; The mine under the tail of the friendly plane is seen from now on.
unveil: ld l,(ix+P_X)
        ld h,(ix+P_X+1)
        bit 0,(ix+P_RIGHT)
        jr nz,.right
        ld de,8
        add hl,de
.right: ld a,h
        or a
        ret nz                  ; not over the field
        ld a,l
        rrca
        rrca
        rrca
        and 31
        add a,(ix+P_ROW)
        ld l,a
        ld h,(ix+P_ROW+1)
        bit SOLID,(hl)
        ret nz
        res AHEAD,(hl)
        ret

; The bombs of the enemy: like the web, but one try in each frame, so that nothing stops.
bomb:   ld a,2
        ld (fallen),a
        ld a,(pass)
        ld de,w_drop
        call reseed
        ld hl,(seed)
        ld (droprng),hl
        ld hl,(seed+2)
        ld (droprng+2),hl
        xor a
        ld (ndrop),a
        ld a,(load)             ; twenty tries for each
        add a,a
        add a,a
        ld b,a
        add a,a
        add a,a
        add a,b
        ld (tries),a
dropone:
        ld a,(load)
        or a
        jr z,dropone.down
        ld hl,(droprng)
        ld (seed),hl
        ld hl,(droprng+2)
        ld (seed+2),hl
        call trydrop
        ld hl,(seed)
        ld (droprng),hl
        ld hl,(seed+2)
        ld (droprng+2),hl
        ld a,(load)
        ld hl,ndrop
        cp (hl)
        jr z,.down
        ld hl,tries
        dec (hl)
        ret nz
.down:  ld a,3
        ld (fallen),a
        ld a,25                 ; now they are seen for half a second
        ld (dropt),a
        ld a,1
        jr whiten

; The new mines blink. A = frames that are left
blinking:
        dec a
        ld (dropt),a
        call blinks
        ret nz
        ld a,b
        and 1
whiten: ld (newlit),a
        ld a,(ndrop)
        or a
        ret z
        ld b,a
        ld hl,drops
.next:  ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        push hl
        push bc
        ex de,hl
        call touch
        pop bc
        pop hl
        djnz .next
        ret

trydrop:
        ld a,31
        call below
        push af
        ld a,31
        call below
        pop bc
        cp b
        jr nc,.column
        ld a,b
.column:
        push af
        ld a,3
        call below
        ld hl,(enemy+P_ROW)
        add a,a
        add a,a
        add a,a
        ld e,a
        ld d,0
        add hl,de
        add hl,de
        add hl,de
        add hl,de
        pop af
        ld e,a
        add hl,de               ; column in the row
        cp 30                   ; not in the way out
        jr nz,.free
        push hl
        ld a,(exit)
        ld b,a
        ld c,30
        ex de,hl
        call cell
        ex de,hl
        or a
        sbc hl,de
        ld de,32
        add hl,de
        ld de,65
        or a
        sbc hl,de
        pop hl
        ret c
.free:  ld a,(hl)
        and 0x7F                ; a flag does not keep it away
        ret nz
        call trapped
        ret c
        ld b,(hl)
        set MINE,(hl)
        call needed
        jr z,.placed
        push bc
        push hl
        call solvable
        pop hl
        pop bc
        jr nz,.placed
        ld (hl),b
        ret
.placed:
        push hl
        ld hl,mines
        call more
        ld hl,dirty
        set 3,(hl)
        ld hl,ndrop
        ld e,(hl)
        inc (hl)
        ld d,0
        ld hl,drops
        add hl,de
        add hl,de
        pop de
        ld (hl),e
        inc hl
        ld (hl),d
        jp around

; Would a mine at HL cut the field here? Z = no: the free cells next to it are connected around it.
needed: push hl
        push bc
        ld ix,ring
        ld b,8
.next:  ld e,(ix+0)
        inc ix
        ld a,e
        rla
        sbc a,a
        ld d,a
        add hl,de
        ld a,(hl)
        and 0x18
        sub 1                   ; carry = free
        rl c
        djnz .next
        ld a,c                  ; bits 7, 5, 3, 1 are the four sides, the others the corners between them
        rlca
        and c
        ld b,a
        ld a,c
        rlca
        rlca
        and b                   ; sides that are linked to the next one
        xor c
        and 0xAA
        ld b,a                  ; those that are not: one of them at most
        dec a
        and b
        pop bc
        pop hl
        ret
ring:   db -32,1,32,32,-1,-1,-32,-32

; Carry = with a mine at HL he could stand between two mines at a wall
trapped:
        ld de,1
        ld bc,32
        call .both
        ret c
        ld de,32
        ld bc,1
.both:  call .one
        ret c
        xor a
        sub e
        ld e,a
        sbc a,a
        sub d
        ld d,a
.one:   push hl
        add hl,de
        ld a,(hl)
        and 0x18
        jr nz,.no
        push hl
        add hl,de
        bit MINE,(hl)
        pop hl
        jr z,.no
        push hl
        add hl,bc
        call .wall
        pop hl
        jr nz,.yes
        or a
        sbc hl,bc
        call .wall
        jr z,.no
.yes:   pop hl
        scf
        ret
.no:    pop hl
        or a
        ret
.wall:  ld a,(hl)
        bit SOLID,a
        ret z
        cp MARGIN
        ret

; ---------------------------------------------------------------- what he asks for: D, E and G
; D: one ping for every mine up to five cells away, the nearest first. The speaker has no left and right, so a ping
; that rises lies to the right and one that falls to the left. Higher is further up, louder is nearer.
sonar:  xor a
        ld (psonar),a
        ld a,(runs)
        cp 2
        ret z
        ld a,(daily)            ; a field without a date shows its mines once
        or a
        jr nz,.sweep
        ld a,(peek)
        or a
        jr nz,.hide
        ld a,(peeked)
        or a
        jr nz,.sweep
        inc a
        ld (peeked),a
        call unpeek.set
        jr .sweep
.hide:  call unpeek
.sweep: ld hl,swept             ; as long as it sounds there is no other one
        ld a,(sfxp+1)
        cp SONG/256
        jr nz,.new
        ld a,(hl)
        or a
        ret nz
.new:   ld (hl),1
        ld hl,SONG
        ld (count),hl
        ld a,16
        ld (rows1),a
        ld b,1                  ; B = how far: rings around him
.ring:  ld a,b
        neg
        ld d,a                  ; D = columns to the right
.column:
        ld a,b
        neg
        ld e,a                  ; E = rows down
.row:   call .look
        ld a,e
        cp b
        jr z,.done
        ld a,d
        call .size
        cp b
        ld a,b                  ; at the left and right edge of the ring cell after cell, between them its two ends
        jr nz,.edge
        ld a,e
        inc a
.edge:  ld e,a
        jr .row
.done:
        ld a,d
        inc d
        cp b
        jr nz,.column
        inc b
        ld a,b
        cp 6
        jr nz,.ring
        ld hl,(count)
.end:   ld (hl),0
        ld de,SONG
        or a
        sbc hl,de
        ld hl,SONG
        jp nz,answer
        ld hl,s_clear
        jp answer
.size:  or a
        ret p
        neg
        ret
.look:  ld hl,(cellp)
        ld a,l
        and 31
        add a,d
        cp 32
        ret nc
        ld a,l                  ; the same row, so nothing is carried
        add a,d
        ld l,a
        ld a,e                  ; and 32 * E
        rrca
        rrca
        rrca
        and 0xE0
        add a,l
        ld l,a
        ld a,h
        adc a,0
        bit 7,e
        jr z,.below
        dec a
.below: ld h,a
        cp MAP/256              ; five rows above the field there is other memory
        ret c
        cp MAP/256+3
        ret nc
        cp MAP/256+2
        jr c,.inside
        ld a,l
        cp 0x40
        ret nc
.inside:
        bit MINE,(hl)
        ret z
        ld a,(rows1)
        or a
        ret z
        dec a
        ld (rows1),a
        push bc
        push de
        ld a,e                  ; the tone: a table from five rows up to five rows down
        add a,5
        add a,a
        ld hl,pings
        add a,l
        ld l,a
        jr nc,.near
        inc h
.near:  ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ld a,b
        ld bc,loudness
        add a,c
        ld c,a
        jr nc,.loud
        inc b
.loud:  ld a,(bc)
        ld c,a                  ; how loud
        ld a,d
        ld de,(count)
        ld b,1                  ; twice one frame
        call ping
        ld a,4                  ; and 80 ms of silence
        call pingrest
        ld (count),de
        pop de
        pop bc
        ret

; Into the made-up sound at DE: a ping of two halves with B frames each, HL = its tone, C = how loud, A = columns to
; the right: it rises to a mine at the right, it falls to one at the left.
ping:   push af
        push hl
        or a
        jr z,.first
        jp m,.falls
        call lower
        jr .first
.falls: call higher
.first: call .write
        pop hl
        pop af
        or a
        jr z,.write
        jp m,.low
        call higher
        jr .write
.low:   call lower
.write: ld a,b
        ld (de),a
        inc de
        ld a,c
        ld (de),a
        inc de
        ld a,l
        ld (de),a
        inc de
        ld a,h
        ld (de),a
        inc de
        ret
; A frames of silence
pingrest:
        ld (de),a
        inc de
        xor a
        ld (de),a
        inc de
        inc de
        inc de
        ret
; An eighth higher or lower
higher: push de
        call eighth
        add hl,de
        pop de
        ret
lower:  push de
        call eighth
        or a
        sbc hl,de
        pop de
        ret
eighth: ld d,h
        ld e,l
        srl d
        rr e
        srl d
        rr e
        srl d
        rr e
        ret

; E: the beacon of the way out. The higher the further up it is, the louder the nearer. Twice when he is level with it.
wayout: ld a,(exit)
        ld b,a
        ld c,31
        call cell
        call apart
        ld b,5
        ld a,e
        or a
        jr nz,.one
        ld b,4
        push hl
        push bc
        ld de,SONG
        xor a
        call ping.write
        ld a,3
        call pingrest
        pop bc
        pop hl
        call ping.write
        jr sung
.one:   ld de,SONG
        xor a
        ld b,10
        call ping.write
sung:   xor a
        ld (de),a
        ld (swept),a
        ld hl,SONG
        jp answer

; G: the nearest gem in the same way, and as the pings of the sonar it rises to the right and falls to the left.
nugget: ld hl,MAP
        ld de,0
        ld c,0xFF               ; how far the nearest one is, DE = its cell
.next:  ld a,(hl)
        and 0x1C
        cp GEMS
        call z,.gem
        inc hl
        ld a,h
        cp MAP/256+2
        jr nz,.next
        ld a,l
        cp 0x40
        jr nz,.next
        ld a,d
        or a
        ld hl,s_clear
        jp z,answer
        ex de,hl
        call apart
        ld b,4
        ld a,d
        ld de,SONG
        call ping
        jr sung
.gem:   push de
        push bc
        push hl
        call apart
        ld a,d
        call sonar.size
        ld b,a
        ld a,e
        call sonar.size
        add a,b
        pop hl
        pop bc
        pop de
        cp c
        ret nc
        ld c,a
        ld d,h
        ld e,l
        ret

; From him to the cell HL: D = columns to the right, E = rows down, HL = the tone, C = how loud
apart:  ld de,(cellp)
        ld a,l
        and 31
        ld b,a
        ld a,e
        and 31
        ld c,a
        ld a,b
        sub c
        push af
        call rowof
        ld b,a
        ex de,hl
        call rowof
        ld c,a
        ld a,b
        sub c
        ld e,a
        pop af
        ld d,a
        push de
        call sonar.size
        ld c,a
        ld b,0
        ld hl,faint
        add hl,bc
        ld c,(hl)
        ld a,e                  ; 440 Hz and 18 Hz for each row
        neg
        ld hl,TONE440
        ld de,TONE18
        or a
        jr z,.done
        jp p,.up
        neg
        ld de,-TONE18
.up:    ld b,a
.each:  add hl,de
        djnz .each
.done:  pop de
        ret
; A = the row of cell HL
rowof:  ld a,h
        sub MAP/256
        push hl
        ld h,a
        add hl,hl
        add hl,hl
        add hl,hl
        ld a,h
        pop hl
        ret

; Every mine is seen, or no longer.
unpeek: xor a
.set:   ld (peek),a
        ld hl,MAP
.next:  bit MINE,(hl)
        push hl
        call nz,touch
        pop hl
        inc hl
        ld a,h
        cp MAP/256+2
        jr nz,.next
        ld a,l
        cp 0x40
        jr nz,.next
        ret

; ---------------------------------------------------------------- pictures
; The whole field
field:  ld hl,MAP
.next:  call cellpaint
        inc hl
        ld a,h
        cp MAP/256+2
        jr nz,.next
        ld a,l
        cp 0x40
        jr nz,.next
        ret

; A cell that has changed. Whoever stands or flies there is drawn again in the next frame.
touch:  ld a,1
        ld (redo),a

; Cell HL without what moves over it: a mine that is seen, over a flag, over the night, over the ground. HL stays.
; Every cell belongs to one thing only, so there is no colour clash anywhere.
cellpaint:
        ld a,(hl)
        bit SOLID,a
        jr nz,.wall
        ld a,(newlit)
        or a
        jr z,.mine
        call .isnew
        jr z,.white
.mine:  bit MINE,(hl)
        jr z,.flag
        ld a,(hl)
        and 1<<SHOWN|1<<AHEAD
        cp 1<<SHOWN
        jr z,.seen
        ld a,(peek)
        or a
        jr nz,.seen
.flag:  bit FLAG,(hl)
        jr z,.ground
        ld de,tiles+8*T_FLAGGED
        ld a,0x45
        jp paint
.seen:  ld a,(hl)
        and 3
        ld de,mineinks
        call pick
        ld de,tiles+8*T_MINE
        jr paint
.white: ld de,tiles
        ld a,0x7F
        jr paint
.wall:  rlca
        rlca
        rlca                    ; bit 5 of the cell is now bit 0
        ld c,a
        ld a,(hl)
        and 7
        bit 0,c
        jr z,.low
        add a,8
.low:   ld c,a
        ld de,wallinks
        call pick
        push af
        ld a,c
        add a,T_WALLS
        call tile
        pop af
        jr paint
.ground:
        ld a,(hl)
        bit MINE,a
        jr nz,.bare
        and 7
        jr nz,.other
.bare:  call soil
        ld a,(night)
        or a
        ld a,0
        jr nz,paint
        ld a,c
        jr paint
.other: dec a
        jr nz,.thing
        call soil
        ld a,b
        jr paint
.thing: dec a                   ; a grave, or a gem of four kinds
        ld de,tiles+8*T_GRAVE
        ld b,7
        jr z,.ink
        dec a
        dec a
        ld de,geminks
        call pick
        ld b,a
        ld de,tiles+8*T_GEM
.ink:   ld a,b
        jr paint
; Z = one of the mines that have just come down
.isnew: ld a,(ndrop)
        or a
        jr z,.no
        ld b,a
        ld de,drops
.each:  ld a,(de)
        inc de
        cp l
        ld a,(de)
        inc de
        jr nz,.not
        cp h
        ret z
.not:   djnz .each
.no:    or 1
        ret

; Characters DE in colours A at the cell HL, which stays.
paint:  push hl
        push af
        ld a,h
        sub MAP/256
        or 0x58
        ld h,a
        pop af
        ld (hl),a
        ld a,h
        and 3
        add a,a
        add a,a
        add a,a
        or 0x40
        ld h,a
        call character
        pop hl
        ret
character:
        ld b,8
.line:  ld a,(de)
        ld (hl),a
        inc de
        inc h
        djnz .line
        ret

; A = the byte number A at DE
pick:   add a,e
        ld e,a
        ld a,(de)
        ret nc
        inc d
        ld a,(de)
        ret

; DE = the picture number A
tile:   push hl
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        ld de,tiles
        add hl,de
        ex de,hl
        pop hl
        ret

; The ground at HL: DE = its picture, C = its colours, B = those of the trail
soil:   ld de,(land)
        ld a,l
        rrca
        rrca
        rrca
        rrca
        rrca
        xor l
        rra                     ; carry = column and row together are odd
        push hl
        ex de,hl
        ld c,(hl)
        inc hl
        jr nc,.even
        ld c,(hl)
.even:  inc hl
        ld b,(hl)
        pop hl
        ld de,tiles+8*T_GROUND
        ret nc
        ld de,tiles+8*T_GROUND+8
        ret
land:   dw 0

; Day or night: only the colours of the ground that nobody has walked on change.
dusk:   ld a,1
        ld (redo),a
        ld hl,MAP
.next:  ld a,(hl)
        and 1<<FLAG|1<<SOLID
        jr nz,.skip
        bit MINE,(hl)
        jr z,.empty
        ld a,(peek)
        or a
        jr nz,.skip
        ld a,(hl)
        and 1<<SHOWN|1<<AHEAD
        cp 1<<SHOWN
        jr z,.skip
        jr .ground
.empty: ld a,(hl)
        and 7
        jr nz,.skip
.ground:
        call soil
        ld a,(night)
        or a
        jr z,.day
        ld c,0
.day:   ld a,h
        push hl
        sub MAP/256
        or 0x58
        ld h,a
        ld (hl),c
        pop hl
.skip:  inc hl
        ld a,h
        cp MAP/256+2
        jr nz,.next
        ld a,l
        cp 0x40
        jr nz,.next
        ld a,(newlit)           ; mines that have just been dropped stay white
        or a
        ret z
        jp whiten

; What moves: first the cells where it was, then the man, the enemy and the friend where they are.
draw:   ld a,(runs)
        cp 2
        ret z
        ld a,(lit)              ; a white field: its colours are put away and would come back without this
        or a
        ret nz
        ld hl,redo
        ld a,(hl)
        or a
        ret z
        ld (hl),0
        ld hl,moving
        ld a,(hl)
        ld (hl),0
        inc hl
        or a
        jr z,.man
        ld b,a
.back:  ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        push hl
        push bc
        ex de,hl
        call cellpaint
        pop bc
        pop hl
        djnz .back
.man:   call man
        ld ix,enemy
        call plane
        ld ix,friend

; The plane IX
plane:  ld a,(ix+P_ON)
        or a
        ret z
        ld a,T_PLANE
        add a,(ix+P_RIGHT)
        call tile
        ld a,(ix+P_X)
        and 7
        ld c,a
        push bc
        call slidex
        pop bc
        ld l,(ix+P_X)           ; its column, two to the left of the field are possible
        ld h,(ix+P_X+1)
        ld de,16
        add hl,de
        srl h
        rr l
        srl l
        srl l
        ld a,l
        sub 2
        ld de,slides
        call .part
        ld a,c
        or a
        ret z
        ld a,b
        inc a
        ld de,slides+8
.part:  ld b,a
        cp 32
        ret nc
        ld l,(ix+P_ROW)
        ld h,(ix+P_ROW+1)
        add a,l
        ld l,a
        ld a,(ix+P_INK)
        push bc
        call put
        pop bc
        ret

man:    ld a,(phase)
        dec a
        jr nz,.whole
        ld a,(flash)            ; the explosion, two pictures
        cp 16
        ld a,T_BLAST
        jr nc,.blast
        inc a
.blast: call tile
        ld hl,(cellp)
        ld a,0x56
        jr put
.whole: ld a,(face)
        ld b,a
        add a,a
        ld hl,stride
        add a,(hl)
        add a,T_MAN
        call tile
        ld a,(walk)
        or a
        jr z,.stands
        dec a
        ld hl,strides2
        add a,l
        ld l,a
        jr nc,.near
        inc h
.near:  ld a,(hl)
        or a
        jr nz,.walks
.stands:
        ld hl,(cellp)
        ld a,0x47
        jr put
.walks: ld c,a
        ld hl,(cellp)
        bit 1,b                 ; down and left, up and right
        jr nz,.further
        ld a,b
        or a
        jr nz,.right
        ld a,8                  ; up
        sub c
        ld c,a
        call slidey
        ld de,-32
        add hl,de
        jr .down
.right: call slidex
        ld a,1
        jr .both
.further:
        ld a,b
        cp LEFT
        jr z,.left
        call slidey
        ld a,32
        jr .both
.down:  ld a,32
        jr .both
.left:  ld a,8
        sub c
        ld c,a
        call slidex
        dec hl
        ld a,1
.both:  push af                 ; how far the second cell is from the first
        push hl
        ld de,slides
        ld a,0x47
        call put
        pop hl
        pop af
        ld e,a
        ld d,0
        add hl,de
        dec a
        jr nz,.second
        ld a,l                  ; the way out: the other half is out of the picture
        and 31
        ret z
.second:
        ld de,slides+8
        ld a,0x47

; Something that moves is in cell HL: characters DE, colours A.
put:    push hl
        push af
        push de
        ex de,hl
        ld hl,moving
        ld a,(hl)
        inc (hl)
        inc hl
        add a,a
        add a,l
        ld l,a
        jr nc,.near
        inc h
.near:  ld (hl),e
        inc hl
        ld (hl),d
        pop de
        pop af
        pop hl
        jp paint

strides2: db 0,1,1,2,3,4,4,5,6,7,7   ; a step in whole pixels

; DE = characters, C = 1 to 7 rows down: into `slides`. HL stays.
slidey: push hl
        push de
        ld hl,slides
        ld b,16
.clear: ld (hl),0
        inc hl
        djnz .clear
        pop hl
        ld de,slides
        ld a,e
        add a,c
        ld e,a
        ld bc,8
        ldir
        pop hl
        ret

; The same to the right
slidex: push hl
        ld hl,slides
        ld b,8
.line:  ld a,(de)
        inc de
        push de
        ld d,a
        ld e,0
        ld a,c
        or a
        jr z,.done
.bit:   srl d
        rr e
        dec a
        jr nz,.bit
.done:  ld (hl),d
        ld a,l
        add a,8
        ld l,a
        ld (hl),e
        sub 7
        ld l,a
        pop de
        djnz .line
        pop hl
        ret

; ---------------------------------------------------------------- the six lines under the field
; Whatever is out of date, one thing in each frame, so that the speaker gets its share. The detector comes first.
hudall: call hud
        ld a,(dirty)
        or a
        jr nz,hudall
        ret
hud:    ld hl,dirty
        ld a,(hl)
        or a
        ret z
        ld de,huds
        ld b,1
.find:  rrca
        jr c,.this
        inc de
        inc de
        rlc b
        jr .find
.this:  ld a,(hl)
        xor b
        ld (hl),a
        ex de,hl
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        jp (hl)
huds:   dw detector,points5,right,left,sun,sack,clock,hearts

detector:
        ld bc,20*256+24
        ld a,0x45
        ld (glyph.attr+1),a
        ld a,C_LEFT
        call letter
        ld hl,near4
        ld e,(hl)
        ld d,0                  ; four lamps: yellow up to two mines, red from three on
.lamp:  ld a,d
        cp e
        ld a,T_LAMP
        ld h,0x46
        jr c,.on
        inc a
        ld h,1
        jr .show
.on:    ld a,e
        cp 3
        ld a,T_LAMP
        jr c,.show
        ld h,0x42
.show:  push de
        call symbol
        pop de
        inc d
        ld a,d
        cp 4
        jr nz,.lamp
        ld a,0x45
        ld (glyph.attr+1),a
        ld a,C_RIGHT
        call letter
        inc c
        ld a,(far4)
        or a
        ld a,T_LAMP
        ld h,0x45
        jr nz,symbol
        inc a
        ld h,0x42

; Picture A in colours H at B, C; then the next column
symbol: push bc
        push hl
        call tile
        ld a,b                  ; the lines under the field as if the map went on
        rrca
        rrca
        rrca
        ld l,a
        and 3
        add a,MAP/256
        ld h,a
        ld a,l
        and 0xE0
        or c
        ld l,a
        pop af
        call paint
        pop bc
        inc c
        ret

points5:
        ld a,T_SCORE
        ld bc,20*256
        call print
        ld hl,score
        ld a,0x47
        ld (glyph.attr+1),a

; At least five digits of the score at HL
digits5:
        ld a,(hl)
        inc hl
        and 0xF0
        jr z,.five
        rrca
        rrca
        rrca
        rrca
        push hl
        call letter
        pop hl
.five:  jp digits6.rest

; On the right: SCOUT until the first step, then the chain or the level
right:  ld a,(runs)
        or a
        ld a,T_IDLE
        ld c,27
        jr z,.write
        ld hl,(combo)
        ld a,h
        or a
        jr nz,.combo
        ld a,l
        cp 2
        jr nc,.combo
        ld a,(level)
        inc a
        ld (levno),a
        ld l,a
        ld h,0
        ld b,27
        ld a,T_LEVEL
        jr .count
.combo: ld a,T_COMBO
        ld b,24
.count: push af
        ld a,b                  ; every digit more moves it to the left
        ld de,10
        or a
        sbc hl,de
        jr c,.place
        dec a
        ld de,90
        sbc hl,de
        jr c,.place
        dec a
.place: ld c,a
        pop af
.write: push af
        ld a,0x47               ; NO SCORE blinks
        ld (glyph.attr+1),a
        ld a,c
        push af
        ld bc,21*256+21
.clear: ld a,SPACE
        call letter
        pop af
        push af
        cp c
        jr nz,.clear
        pop af
        pop af
        jp print

left:   ld a,T_MINES
        ld bc,21*256
        jp print

sun:    ld a,(night)
        or a
        ld a,T_DAY
        jr z,.day
        ld a,T_NIGHT
.day:   ld bc,22*256
        jp print

sack:   ld bc,18*256
        ld d,0                  ; kind
.kind:  ld hl,bag
        ld e,d
        ld a,d
        ld d,0
        add hl,de
        ld d,a
        ld e,(hl)
.one:   ld a,e
        or a
        jr z,.next
        dec e
        push de
        ld a,d
        ld de,geminks
        call pick
        ld h,a
        ld a,T_GEM
        call symbol
        pop de
        ld a,c
        cp 32
        ret z
        jr .one
.next:  inc d
        ld a,d
        cp 4
        jr nz,.kind
        jp blankrow

clock:  ld hl,(tsec)
        push hl
        ld a,(tsub)
        or a
        jr z,.whole
        inc hl
.whole: ld de,61                ; the last minute
        or a
        sbc hl,de
        pop hl
        ld a,T_LATE
        jr c,.late
        ld a,T_TIME
.late:  push af
        call minutes
        pop af
        ld bc,19*256
        call print
        ld a,SPACE              ; nine minutes are shorter than ten
        call glyph
        inc c
        ld a,(enemy+P_ON)
        or a
        ld a,T_ENEMY
        jr nz,.banner
        ld a,(friend+P_ON)
        or a
        jp z,blankrow
        ld a,T_FRIEND
.banner:
        ld c,18
        call print
        ld a,c                  ; one of them is a character shorter
        cp 32
        ret z
        jp blankrow

; HL seconds into `minute` and `second`
minutes:
        ld de,60
        ld a,0xFF
.sub:   inc a
        or a
        sbc hl,de
        jr nc,.sub
        add hl,de
        ld (minute),a
        ld a,l
        ld (second),a
        ret

hearts: ld a,T_LIVES
        ld bc,23*256
        call print
        ld a,(lives)
        cp 13
        jr c,.fits
        ld a,12
.fits:  ld e,a
.next:  ld a,e
        or a
        jr z,.rest
        dec e
        push de
        ld a,T_HEART
        ld h,0x42
        call symbol
        pop de
        jr .next
.rest:  ld a,SPACE
        call letter
        ld a,c
        cp 19
        jr c,.rest
        ld a,(daily)
        or a
        ret nz
        ld a,T_RANDOM
        jp print

; ---------------------------------------------------------------- the end of a level and of a run
finished:
        call silent
        call hudall
        ld a,4
        ld (edge),a
        out (0xFE),a
        ld hl,0x5800            ; the field steps back
        ld bc,576
.dim:   ld a,(hl)
        or a
        jr z,.black
        ld (hl),1
.black: inc hl
        dec bc
        ld a,b
        or c
        jr nz,.dim
        ld a,T_DONE
        ld b,7
        call middle
        ld b,9
        call result
        ld a,T_READY
        ld b,11
        call middle
        ld a,SONG_DONE
        call song
        ld hl,125
        ld (patience),hl
        ld hl,s_done            ; or the four tones of the web, before the plane sows
        call tuned
        call z,say.now
.tones: call idle
        ld a,(sfxp+1)
        or a
        jr nz,.tones
        ld hl,level
        ld a,(hl)
        cp 9
        jr z,.last
        inc (hl)
        call sow                ; meanwhile the plane sows the next one
.last:  call idle
        ld hl,(patience)
        ld a,h
        or l
        jr nz,.last
        ld a,(phase)            ; a new field begins with zero
        or a
        jp z,enter
won:    ld a,4
        call curtain
        ld a,T_WON0
        ld b,0
        call line
        ld a,T_WON1
        ld b,2
        call line
        ld a,T_WON2
        ld b,3
        call line
        ld b,5
        call result
        ld b,7
        call statistics
        ld a,T_ANYKEY
        ld b,17
        call line
        ld a,SONG_WON
        ld hl,s_done
        jr ending

over:   ld a,2
        call curtain
        call hudall
        ld a,T_OVER
        ld b,1
        call line
        ld b,3
        call result
        ld b,5
        call statistics
        ld a,T_ANYKEY
        ld b,15
        call line
        ld a,SONG_OVER
        ld hl,s_over
ending: push hl
        call song
        xor a
        ld (said),a
        pop hl
        call tuned              ; where no tune plays, the tones of the web
        call z,say
        ld hl,25                ; whoever still walks does not miss it
        ld (patience),hl
.still: call idle
        ld hl,(patience)
        ld a,h
        or l
        jr nz,.still
.wait:  ld hl,0xFFFF
        ld (patience),hl
        call tune
        call newkey
        jr c,.wait
        cp C_M
        jr nz,.done
        call hush
        jr .wait
.done:  call ranked
        jp title

; The border in colour A, no sound, and nothing in the field
curtain:
        ld (edge),a
        out (0xFE),a
        call silent
        xor a
        ld (lit),a
blackout:
        ld hl,0x5800
        ld de,0x5801
        ld bc,575
        ld (hl),0
        ldir
        ld hl,0x4000
        ld de,0x4001
        ld bc,4095
        ld (hl),l
        ldir
        ld hl,0x5000
.line:  ld b,64
.byte:  ld (hl),0
        inc l
        djnz .byte
        ld l,b
        inc h
        ld a,h
        cp 0x58
        jr nz,.line
        ret

; Text A in the middle of row B, and nothing else in that row
middle: call text
        ld c,0
        ld e,0x47
.next:  ld a,(hl)
        inc hl
        cp BLINK
        jr z,.blink
        jr nc,.ink
        cp SPACE
        jr nz,.text
        inc c
        jr .next
.ink:   and 15
        xor 0x48                ; they are all bright
        ld e,a
        jr .next
.blink: set 7,e
        jr .next
.text:  dec hl
        ld a,e
        jp print.ink

; The score in the middle of row B
result: ld c,10
        ld a,(score)
        cp 0x10
        jr c,.short
        dec c
.short: ld a,T_POINTS
        call print
        ld hl,score
        jp digits5

; Nine lines from row B on
statistics:
        ld a,T_S_TIME
        ld hl,values
.next:  push af
        push hl
        push bc
        ld c,4
        call print
        pop bc
        pop hl
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        push hl
        push bc
        ld hl,digits
        ld (count),hl
        ld hl,.value
        push hl
        push de
        ret                     ; to the routine of the table
.value: pop bc
        push bc
        ld hl,(count)           ; its characters end in column 26
        ld de,digits
        or a
        sbc hl,de
        ld a,27
        sub l
        ld c,a
        ld a,l
        ex de,hl
.each:  push af
        ld a,(hl)
        inc hl
        push hl
        call letter
        pop hl
        pop af
        dec a
        jr nz,.each
        pop bc
        pop hl
        pop af
        inc b
        inc a
        cp T_S_HITS+1
        jr nz,.next
        ret
values: dw v_time,v_level,v_steps,v_backs,v_combo,v_deaths,v_gems,v_flags,v_hits

v_time: ld hl,(esec)
        call minutes            ; a run lasts less than 256 minutes
        ld a,(minute)
        call byte
        ld a,C_COLON
        call add1
        ld a,(second)
        cp 10
        ld a,0
        call c,add1
        ld a,(second)
        jr byte
v_level:
        ld a,(level)
        inc a
        call byte
        ld a,C_SLASH
        call add1
        ld a,10
byte:   ld l,a
        ld h,0
        jp decimal
v_steps:
        ld hl,(steps)
        jp decimal
v_combo:
        ld hl,(bestc)
        jp decimal
v_deaths:
        ld hl,(deaths)
        jr decimal
v_flags:
        ld hl,(flagged)
        jr decimal
v_gems: ld hl,(picked)
        call decimal
        ld a,C_SLASH
        call add1
        ld a,(level)            ; twelve in each field
        inc a
        ld b,a
        add a,a
        add a,b
        add a,a
        add a,a
        jr byte
v_backs:
        ld hl,(backs)
        ld de,(steps)
        jr percent
v_hits: ld hl,(onmines)
        ld de,(flagged)
; HL (HL of DE in percent, a half goes up)
percent:
        push hl
        push de
        call decimal
        ld a,SPACE
        call add1
        ld a,C_OPEN
        call add1
        pop de
        pop bc
        ld a,d
        or e
        ld l,a
        ld h,a
        jr z,.known
        ld h,d                  ; 200 times BC on top of DE, and how many times 2 * DE is in it
        ld l,e
        push hl
        add hl,hl
        ex de,hl
        pop hl
        ld a,200
        push af
        xor a
        ld (rows1),a
        pop af
.add:   add hl,bc
        or a
        sbc hl,de
        jr c,.less
        push hl
        ld hl,rows1
        inc (hl)
        pop hl
        jr .count
.less:  add hl,de
.count: dec a
        jr nz,.add
        ld a,(rows1)
        ld l,a
        ld h,0
.known: call decimal
        ld a,C_PERCENT
        call add1
        ld a,C_CLOSE

; One more character of a value
add1:   push hl
        ld hl,(count)
        ld (hl),a
        inc hl
        ld (count),hl
        pop hl
        ret

; HL without zeros at the beginning
decimal:
        ld c,0                  ; 1 = there was a digit
        ld de,10000
        call .digit
        ld de,1000
        call .digit
        ld de,100
        call .digit
        ld de,10
        call .digit
        ld a,l
        jr add1
.digit: ld a,0xFF
.sub:   inc a
        or a
        sbc hl,de
        jr nc,.sub
        add hl,de
        or a
        jr nz,.write
        bit 0,c
        ret z
.write: ld c,1
        jr add1

; ---------------------------------------------------------------- the five best
; A daily run with enough points gets a name of up to three letters or digits.
ranked: ld a,(daily)
        or a
        ret z
        ld hl,score
        ld a,(hl)
        inc hl
        or (hl)
        inc hl
        or (hl)
        ret z
        ld de,score
        call where
        ret nc
        ld (place),hl
        push bc
        call name
        pop bc
        call room
        ld de,(place)
        ld hl,newname
        ld bc,3
        ldir
        ld hl,score
        ld bc,3
        ldir
        ld a,(level)
        ld (de),a
        inc de
        ld hl,date+4
        call .two
.two:   ld a,(hl)
        inc hl
        rlca
        rlca
        rlca
        rlca
        or (hl)
        inc hl
        ld (de),a
        inc de
        ret

; HL = where the score at DE goes: behind all that are as good. B = how many lines there are from here on. No carry = nowhere.
where:  ld hl,table
        ld b,5
.find:  push hl
        push de
        inc hl
        inc hl
        inc hl
        ld c,3
.digits:
        ld a,(de)
        cp (hl)
        jr nz,.differ
        inc hl
        inc de
        dec c
        jr nz,.digits
.differ:
        pop de
        pop hl
        jr z,.next
        ccf
        ret c
.next:  ld a,l
        add a,ENTRY
        ld l,a
        djnz .find
        or a
        ret

; The lines from (place) on move down, B of them with the one that falls out.
room:   dec b
        ret z
        ld hl,0
        ld de,ENTRY
.more:  add hl,de
        djnz .more
        ld b,h
        ld c,l
        ld hl,table+4*ENTRY-1
        ld de,table+5*ENTRY-1
        lddr
        ret

name:   ld a,SONG_NONE
        call song
        call silent
        call cls
        ld a,T_NAME0
        ld b,5
        call line
        ld a,T_NAME1
        ld b,7
        call line
        ld a,T_NAME2
        ld b,11
        call line
        ld a,T_NAME3
        ld b,12
        call line
        ld hl,newname
        ld b,4
        call zero
        ld a,SPACE
        ld (newname),a
        ld (newname+1),a
        ld (newname+2),a
.show:  ld bc,9*256+13
        ld d,0
.each:  ld a,(newname+3)
        cp d
        ld a,0x47
        jr nz,.plain
        ld a,0xC7               ; the place of the next one blinks
.plain: ld (glyph.attr+1),a
        ld hl,newname
        ld e,d
        ld a,d
        ld d,0
        add hl,de
        ld d,a
        ld a,(hl)
        cp SPACE
        jr nz,.full
        ld a,C_LINE
.full:  call letter
        inc c
        inc d
        ld a,d
        cp 3
        jr nz,.each
.key:   call sync
        call newkey
        jr c,.key
        ld hl,newname+3
        ld e,(hl)
        cp ENTER
        jr z,.done
        cp SPACE
        jr z,.key
        cp C_A+26
        jr nc,.key
        cp 10
        jr nc,.fits
        ld d,a
        ld a,(ROWS)             ; CAPS SHIFT and 0 are DELETE, with another digit it is an arrow
        rra
        ld a,d
        jr nc,.fits
        or a
        jr nz,.key
        or e
        jr z,.key
        dec (hl)
        dec e
        ld a,SPACE
        jr .store
.fits:  ld d,a
        ld a,e
        cp 3
        jr z,.key
        inc (hl)
        ld a,d
.store: ld d,0
        ld hl,newname
        add hl,de
        ld (hl),a
        jr .show
.done:  ld a,e
        or a
        jr z,.key
        ret

; ---------------------------------------------------------------- the tape
; What is kept is a pause with all that belongs to it, and the five best. Whoever loads it is in the same pause again, to the frame.
; Without a run (`runs` is not 2) only the five best count. The tape of a 48K does for a 128K, and the other way round.
kept:   dw seed,daily+1-seed
        dw newlit,LEVEL+LEVELSIZE-newlit
        dw MAP,576
        dw table,5*ENTRY
SEEDS   equ daily+1-seed
RUNLONG equ LEVEL+LEVELSIZE-newlit
BEST5   equ BUFFER+SEEDS+RUNLONG+576    ; the table in it
KEPT    equ SEEDS+RUNLONG+576+5*ENTRY   ; and behind all that four bytes of `sign`
label:  db 3                    ; CODE
        db 77,73,78,69,70,73,69,76,68,32        ; MINEFIELD
        dw KEPT+4,BUFFER,32768
LABEL   equ 17

; Between the game and BUFFER. Carry = back into the game, but the table is left out, see `merge`.
swap:   ld hl,kept
        ld de,BUFFER
        ld a,4
        jr nc,.next
        dec a
.next:  push af
        ld c,(hl)
        inc hl
        ld b,(hl)
        inc hl
        push bc
        ld c,(hl)
        inc hl
        ld b,(hl)
        inc hl
        ex (sp),hl
        jr nc,.out
        ex de,hl
.out:   ldir
        jr nc,.done
        ex de,hl
.done:  pop hl
        pop af
        dec a
        jr nz,.next
        ret

; seed = the hash of BUFFER. The one byte of parity on a tape misses too much, and a run that somebody has written by hand
; should not get into the table, as on the web.
sign:   ld hl,0x9DC5
        ld (seed),hl
        ld (seed+2),hl
        ld hl,BUFFER
        ld de,KEPT
.next:  ld a,(hl)
        inc hl
        call stir
        dec de
        ld a,d
        or e
        jr nz,.next
        ret

; Texts from A on, one in each row of the list HL
lines:  ld b,(hl)
        inc hl
        bit 7,b
        ret nz
        push hl
        push af
        call line
        pop af
        pop hl
        inc a
        jr lines

; S: onto the tape. The rows of the field are used for it.
keep:   call blackout
        ld a,T_SAVE0
        ld hl,taperows
        call lines
.ask:   call sync
        call newkey
        jr c,.ask
        cp SPACE
        ret z
        cp ENTER
        jr nz,.ask
        ld a,T_SAVING
        ld b,9
        call line
        or a
        call swap
        call sign
        ld hl,seed
        ld de,BUFFER+KEPT
        ld bc,4
        ldir
        ld hl,BUFFER            ; `sign` has used it
        ld de,seed
        ld c,4
        ldir
        call deaf
        ld ix,label
        ld de,LABEL
        xor a
        call 0x04C6
        jr nc,.end
        ld b,2                  ; a second between the two, as BASIC leaves it
        ld hl,0
.rest:  dec hl
        ld a,h
        or l
        jr nz,.rest
        djnz .rest
        ld ix,BUFFER
        ld de,KEPT+4
        ld a,SHIFT
        call 0x04C6
.end:   call awake
        ret nc                  ; SPACE
        ld a,T_SAVED
        ld hl,s_done

; Text A, the sound HL and any key
notice:  push hl
        ld b,9
        call line
        pop hl
        call say.now
.key:   call sync
        call newkey
        jr c,.key
        ret
taperows: db 3,6,14,255

; The two routines of the ROM are entered behind their first instructions, which would lead back through its messages. A divMMC and
; the emulators look at just these places. Carry = done, no carry = SPACE or, while loading, not what was asked for.
; A = kind of block, IX = where, DE = how many bytes
heard:  scf
        inc d
        ex af,af'
        dec d
        ld a,0x0F
        out (0xFE),a
        jp 0x0562

; No interrupt from here on, so the music has to stand still, too.
deaf:   di
        ld bc,0xFFFD
        ld a,7
        out (c),a
        ld b,0xBF
        ld a,0x3F
        out (c),a
        ret

; And on again, but not before SPACE is up: it has done its work, and on the title it would start a game. Carry stays.
awake:  push af
        ld a,(edge)
        out (0xFE),a
        ei
.held:  halt
        ld a,(ROWS+15)
        rra
        jr c,.held
        pop af
        ret

; J: from the tape
fetch:  call silent
        call cls
        ld a,T_LOAD0
        ld hl,taperows
        call lines
.again: call deaf
.header:
        ld ix,BUFFER
        ld de,LABEL
        xor a
        call heard
        jr nc,.break
        ld hl,BUFFER
        ld de,label
        ld b,LABEL
.same:  ld a,(de)
        cp (hl)
        jr nz,.header           ; something else, the game itself perhaps
        inc hl
        inc de
        djnz .same
        ld a,T_LOADING
        ld b,9
        call line
        ld ix,BUFFER
        ld de,KEPT+4
        ld a,SHIFT
        call heard
        jr nc,.bad
        call sign
        ld hl,seed
        ld de,BUFFER+KEPT
        ld b,4
.sign:  ld a,(de)
        cp (hl)
        jr nz,.bad
        inc hl
        inc de
        djnz .sign
        call awake
        call merge
        ld a,(BUFFER+SEEDS+runs-newlit)
        cp 2
        jr nz,.table
        ld hl,MAP-64            ; the walls around the field are not on the tape
        ld de,MAP-63
        ld bc,703
        ld (hl),MARGIN
        ldir
        scf
        call swap
        call arrive
        call pausepage
        ld hl,s_done
        call say.now
        jp main
.table: ld a,T_LOADED
        ld hl,s_done
        call notice
        jp title
.break: ld a,0x7F
        in a,(0xFE)
        rra
        jp c,.header
        call awake
        jp title
.bad:   ld a,0x7F
        in a,(0xFE)
        rra
        jr nc,.break
        call awake
        ld a,T_TAPEBAD
        ld b,9
        call line
        ld hl,s_over
        call say.now
.tones: call idle
        ld a,(sfxp+1)
        or a
        jr nz,.tones
        jp .again

; The five of the tape among those that are here, but none of them twice. An empty line is found among the empty ones, too.
merge:  ld hl,BEST5
        ld b,5
.next:  push bc
        push hl
        call .known
        jr z,.skip
        pop de
        push de
        inc de
        inc de
        inc de
        call where
        jr nc,.skip
        ld (place),hl
        call room
        pop hl
        push hl
        ld de,(place)
        ld bc,ENTRY
        ldir
.skip:  pop hl
        ld de,ENTRY
        add hl,de
        pop bc
        djnz .next
        ret
.known: ld de,table             ; Z = the line HL is there
        ld b,5
.line:  push hl
        push de
        ld c,ENTRY
.byte:  ld a,(de)
        cp (hl)
        jr nz,.other
        inc hl
        inc de
        dec c
        jr nz,.byte
.other: pop de
        pop hl
        ret z
        ld a,e
        add a,ENTRY
        ld e,a
        djnz .line
        ret

; ---------------------------------------------------------------- texts
cls:    ld hl,0x4000
        ld de,0x4001
        ld bc,6143
        ld (hl),l
        ldir
        ld hl,0x5800
        ld de,0x5801
        ld bc,767
        ld (hl),0
        ldir
        ret

; Row B with nothing in it. B stays.
clearrow:
        ld c,0
blankrow:                       ; from column C on
        xor a
        ld (glyph.attr+1),a
.next:  ld a,c
        cp 32
        ret nc
        ld a,SPACE
        call letter
        jr .next

; Row B full of dashes
rule:   ld c,0
        ld a,1
        ld (glyph.attr+1),a
.next:  ld a,C_MINUS
        call letter
        ld a,c
        cp 32
        jr nz,.next
        ret

; Text A alone in row B
line:   ld c,0
        call print
        jr blankrow

; HL = text A
text:   ld l,a
        ld h,0
        add hl,hl
        ld de,(lang)
        add hl,de
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ret

; Text A at row B, column C. C moves behind it.
print:  call text
        ld a,0x47
.ink:   ld (glyph.attr+1),a
.next:  ld a,(hl)
        inc hl
        cp BLINK
        jr nc,.special
        push hl
        call letter
        pop hl
        jr .next
.special:
        jr z,.flash
        cp 0xFF
        ret z
        cp NUMBER
        jr nc,.number
        and 15                  ; 0-7 a colour, 8-15 a bright one
        bit 3,a
        jr z,.ink
        xor 0x48
        jr .ink
.flash: ld a,(glyph.attr+1)
        or 0x80
        jr .ink
.number:
        push hl
        ld hl,strip             ; from 0xF0 on without the zeros at the beginning
        ld (hl),a
        and 15
        ld e,a
        add a,a
        add a,e
        ld e,a
        ld d,0
        ld hl,numbers
        add hl,de
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        ld a,(hl)               ; how many digits, bit 7 = the value is a word
        ex de,hl
        ld e,(hl)
        inc hl
        ld d,(hl)
        ex de,hl
        bit 7,a
        jr nz,.word
        ld h,0
.word:  and 7
        call number
        pop hl
        jr .next

; HL with A digits at B, C
number: dec a
        jr z,.last
        push af
        push hl
        add a,a
        ld e,a
        ld d,0
        ld hl,powers-2
        add hl,de
        ld e,(hl)
        inc hl
        ld d,(hl)
        pop hl
        xor a
.sub:   or a
        sbc hl,de
        jr c,.done
        inc a
        jr .sub
.done:  add hl,de
        push hl
        ld hl,strip
        or a
        jr nz,.show
        bit 4,(hl)
        jr nz,.skip
.show:  ld (hl),0
        call letter
.skip:  pop hl
        pop af
        jr number
.last:  ld a,l
        jp letter
powers: dw 10,100,1000,10000

; Character A at row B, column C. BC and DE stay.
glyph:  push bc
        push de
        ld l,a
        ld h,0
        add hl,hl
        add hl,hl
        add hl,hl
        ld de,font
        add hl,de
        ex de,hl
        ld a,b
        rrca
        rrca
        rrca
        ld l,a
        and 3
        or 0x58
        ld h,a
        ld a,l
        and 0xE0
        or c
        ld l,a
.attr:  ld (hl),7
        ld a,b
        and 0x18
        or 0x40
        ld h,a
        call character
        pop de
        pop bc
        ret

; ---------------------------------------------------------------- keys
; The interrupt looks 50 times a second and puts every key that goes down into a queue, so none is lost while the
; processor sows. A key is up when it was up for two frames: a worn keyboard may bounce that long.
; A key is its half-row, 0xFE first, times five and its bit.
scan:   ld hl,ROWS+15
        ld bc,0x7FFE            ; the half-row of CAPS SHIFT comes last
.row:   in a,(c)
        cpl
        and 31
        ld e,a
        ld d,(hl)
        dec hl
        ld a,(hl)
        ld (hl),e
        inc hl
        or e
        ld (hl),a
        dec hl
        ld a,d
        cpl
        and e
        call nz,.fresh
        dec hl
        rrc b
        jr c,.row
        ret
.fresh: push bc
        ld e,a
        ld a,l                  ; twice the number of the half-row
        srl a
        ld d,a
        ld a,l
        add a,a
        add a,d
        ld d,a
        ld b,5
.bit:   srl e
        jr nc,.none
        ld a,d
        or a                    ; CAPS SHIFT
        jr z,.none
        cp 36                   ; SYMBOL SHIFT
        jr z,.none
        push hl
        ld hl,kcount
        ld a,(hl)
        cp 8
        jr nc,.full
        inc (hl)
        inc hl
        add a,l
        ld l,a
        ld (hl),d
.full:  pop hl
.none:  inc d
        djnz .bit
        pop bc
        ret

nokeys: xor a
        ld (kcount),a
        ret

; A = the next key of the queue. Carry = there is none.
nextkey:
        di
        ld hl,kcount
        ld a,(hl)
        or a
        jr z,.none
        dec (hl)
        inc hl
        ld a,(hl)
        ld d,h
        ld e,l
        inc hl
        ld bc,7
        ldir
        ei
        or a
        ret
.none:  ei
        scf
        ret

; The same as a character, ENTER or a number of the font
newkey: call nextkey
        ret c
        ld de,letters
        call pick
        or a
        ret

; A frame in which no key counts but M
idle:   call sync
.key:   call newkey
        ret c
        cp C_M
        call z,hush
        jr .key

; In a level: a direction, or something to do
command:
        call nextkey
        ret c
        ld b,a
        ld de,actions
        call pick
        cp 4
        jr c,.direction
        cp 10
        jr z,.exit
        cp 11
        jr z,.gem
        cp 12
        jr z,.music
        jr nc,command
        ld hl,HELD              ; `step` does it when its time has come
        add a,l
        ld l,a
        ld (hl),1
        jr command
.exit:  call wayout
        jr command
.gem:   call nugget
        jr command
.music: call hush
        jr command
.direction:
        inc a
        ld (pimm),a
        ld (repdir),a
        ld c,a
        ld a,(ROWS+15)          ; with SYMBOL SHIFT it is a flag, and `heading` does not let him go
        and 2
        jr z,.walk
        ld a,c
        ld (pdflag),a
.walk:
        ld a,b
        ld (repkey),a
        ld a,60                 ; 1200 ms until it repeats
        ld (reptime),a
        jr command

; A = direction + 1 that the keyboard asks for in this frame, 0 = none
heading:
        call .asked
        ld c,a
        ld a,(ROWS+15)
        and 2
        ld a,c
        ret z
        xor a
        ret
.asked: ld hl,pimm
        ld a,(hl)
        ld (hl),0
        or a
        ret nz
        ld a,(repdir)
        or a
        ret z
        ld a,(repkey)           ; is it still down?
        ld hl,ROWS+1
.row:   sub 5
        jr c,.bit
        inc l
        inc l
        jr .row
.bit:   add a,6
        ld b,a
        ld a,(hl)
.shift: rrca
        djnz .shift
        jr c,.down
        xor a
        ld (repdir),a
        ret
.down:  ld hl,reptime
        dec (hl)
        ld a,0
        ret nz
        ld (hl),STEP            ; and then with every step
        ld a,(repdir)
        ret

; ---------------------------------------------------------------- the speaker
; An effect: entries of frames, how loud, and the tone as a word. The last one has no frames.
; It takes the place of what sounds now. The second one in the same frame of the game waits for the first.
sayone: call effect
say:    ld a,(said)
        or a
        jr nz,.after
        inc a
        ld (said),a
.now:   ld (sfxp),hl
        ld a,1
        ld (eleft),a
        ld hl,0
        ld (sfxq),hl
        ld (sfxq+2),hl
        ld (sfxq+4),hl
        ret
.after: ex de,hl
        ld hl,sfxp+1
        ld b,4
.next:  ld a,(hl)
        or a
        jr z,.free
        cp d
        jr nz,.other
        dec hl
        ld a,(hl)
        inc hl
        cp e                    ; it waits there already: E and then D is one answer, the last one
        ret z
.other: inc hl
        inc hl
        djnz .next
        ret
.free:  ld (hl),d
        dec hl
        ld (hl),e
        ret
effect: add a,a                 ; HL = number A of the table HL
        ld e,a
        ld d,0
        add hl,de
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ret

; The sound of a key. The beeps of a warning are there to be counted, so it waits until they are over.
answer: push hl
        ld hl,sfxp
        ld b,4
.next:  ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        push hl
        ld hl,s_warn0
        or a
        sbc hl,de
        jr z,.warns
        jr nc,.other
        ld hl,s_gem0
        or a
        sbc hl,de
        jr c,.other
        jr z,.other
.warns: ld a,1
        ld (said),a
.other: pop hl
        djnz .next
        pop hl
        jr say

; Z = no tune plays here, or none is wanted
tuned:  ld a,(quiet)
        dec a
        ret z
        ld a,(playing)
        inc a
        ret

; Nothing sounds, and no key is waiting.
silent: ld hl,0
        ld (sfxp),hl
        ld (sfxq),hl
        xor a
        ld (ewidth),a
        ld (dwidth),a
        ld (said),a
        jp nokeys

; The planes. On the AY the enemy sways between two tones twelve times a second and the friend hums five times a second. On the
; speaker a long tone has a hole in every frame, because the processor paints the plane, and that rattles. So there a plane is a
; beat of less than one frame, ten times a second, and the enemy takes his two tones in turn.
; Before the enemy comes he is heard far away. An effect is more important: the speaker leaves the plane out, the AY takes it down.
drone:  ld hl,dage
        inc (hl)
        jr nz,.young
        ld (hl),256-40          ; everything here comes back after 20 frames
.young: ld a,(hl)
        ld b,a
.tenth: sub 10
        jr nc,.tenth
        add a,10
        ld e,a
        ld a,(runs)
        dec a
        jr nz,.none
        ld a,(enemy+P_ON)
        or a
        jr z,.far
        ld c,75
        ld hl,TONE1380
        ld a,(speaker)
        or a
        ld a,b
        jr nz,.turns
        rra
.turns: rra
        jr nc,.fade
        ld hl,TONE1220
.fade:  ld a,b                  ; it takes a third of a second to become that loud
        cp 15
        jr nc,.full
        add a,a
        add a,a
        add a,b
        cp c
        jr c,.set
.full:  ld a,c
.set:   ld c,a
        ld (dstep),hl
        ld a,(speaker)
        or a
        ld a,(sfxp+1)
        jr z,.chip
        or a
        jr nz,.none
        ld a,e
        or a
        jr z,.beat
        cp 5
        jr nz,.none
.beat:  ld a,c
        jr .store
.chip:  or a
        jr z,.beat
        srl c
        srl c
        jr .beat
.far:   ld hl,TONE1300
        ld a,(near)
        or a
        ld a,FARAWAY            ; as narrow as a pulse can be
        jr nz,.set
        ld a,(friend+P_ON)
        or a
        jr z,.store
        ld hl,hum
        ld a,l
        add a,e
        ld l,a
        jr nc,.near
        inc h
.near:  ld c,(hl)
        ld hl,TONE133
        jr .fade
.none:  xor a
.store: ld (dwidth),a
        ret
hum:    db 0,5,10,15,20,24,20,15,10,5

; The end of a frame of the game. What is left of the fiftieth of a second belongs to the speaker.
; It looks at the tone every 64 T: a multiple of 8, so the ULA delays none of them more than the other. The tone is on for a part
; of its period, the longer the louder. Where there is an AY, the interrupt gives the tones to it.
sync:   call advance
        ld a,0xD8               ; `ret c`, which is never taken. The interrupt makes it `ret nc`.
        ld (tone.end),a
        ld hl,seen
        ld a,(ticks)
        sub (hl)
        jr z,.time
        cp 6
        jr c,.late
        ld a,(ticks)            ; more than a tenth of a second is forgotten, as on the web
        sub 5
        ld (hl),a
        xor a
        jr .back
.late:  inc (hl)
.back:  ld hl,eleft             ; nothing was heard in this one, so the effect gets it back,
        inc (hl)
        dec a
        ret nz
        ld a,(speaker)
        or a
        ret z
        inc (hl)                ; and one more for the short rest of the frame that comes now
        ret
.time:  inc (hl)
        ld a,(speaker)
        or a
        jr z,.rest
        ld a,(ewidth)
        ld de,(estep)
        ld hl,(ephase)
        or a
        jr nz,.sound
        ld a,(dwidth)
        ld de,(dstep)
        ld hl,0                 ; every beat of a plane is the same
        or a
        jr nz,.sound
.rest:  halt
        ret
.sound: ld c,a
        push bc
        push de
        push hl
        exx
        pop hl
        pop de
        pop bc
        ld a,(edge)
        ld (tone.edge1+1),a
        ld (tone.edge2+1),a
        call tone
        ld (ephase),hl
        ld a,(edge)
        out (0xFE),a
        ret
tone:   add hl,de
        ld a,h
        cp c
        sbc a,a
        and 0x10
.edge1: or 0                    ; the colour of the border
        out (0xFE),a
        exx
.end:   ret c
        ld b,0
        add hl,de
        ld a,h
        cp c
        sbc a,a
        and 0x10
.edge2: or 0
        out (0xFE),a
        exx
        jr tone

; The next frame of the effect
advance:
        ld hl,(sfxp)
        ld a,h
        or a
        ret z
        ld a,(eleft)
        dec a
        jr nz,.same
.entry: ld a,(hl)
        inc hl
        or a
        jr z,.over
        ld (eleft),a
        ld a,(hl)
        inc hl
        ld (ewidth),a
        ld e,(hl)
        inc hl
        ld d,(hl)
        inc hl
        ld (estep),de
        ld (sfxp),hl
        ret
.same:  ld (eleft),a
        ret
.over:  ld (ewidth),a
        ld de,sfxp              ; the next one of the queue
        ld hl,sfxq
        ld bc,6
        ldir
        ld (sfxq+4),bc
        ld hl,(sfxp)
        ld a,h
        or a
        jr nz,.entry
        ret

; ---------------------------------------------------------------- 50 times a second
setupint:
        ld hl,0xFE00
        ld de,0xFE01
        ld bc,256
        ld (hl),0xFD
        ldir
        ld a,0xC3
        ld (0xFDFD),a
        ld hl,isr
        ld (0xFDFE),hl
        ld a,0xFF
        ld (playing),a          ; no tune yet
        dec a
        ld i,a
        im 2

; The chip gives back what it was told. Where nothing does so 255 times, there is no chip.
        ld de,0x0001
.ask:   ld bc,0xFFFD
        out (c),d
        ld b,0xBF
        out (c),e
        ld b,0xFF
        in a,(c)
        cp e
        jr nz,.none
        inc e
        jr nz,.ask
.none:  ld a,e
        ld (speaker),a
        ei
        ret

; The music stops and goes on from the same place.
hush:   ld hl,quiet
        ld a,(hl)
        xor 1
        ld (hl),a
        ret

isr:    push af
        push bc
        push de
        push hl
        ld hl,ticks
        inc (hl)
        ld a,0xD0               ; the end of the tones
        ld (tone.end),a
        call elapsed
        call scan
        ld a,(speaker)
        or a
        jr nz,.end              ; without the chip a tune has to wait for `tune`
        call music
        ld a,(dwidth)
        ld b,a
        ld a,(ewidth)
        ld c,a
        or b
        jr z,.tell
        ld hl,AYCOPY+10         ; under an effect or a plane the music steps back
.back:  ld a,(hl)
        sub 4
        jr nc,.soft
        xor a
.soft:  ld (hl),a
        dec l
        bit 3,l
        jr nz,.back
        ld a,c
        or a
        jr z,.plane
        ld (hl),0x38            ; the effect takes the place of the drums, a plane that of the third voice
        push bc
        ld de,(estep)
        ld l,0
        call chip
        pop bc
.plane: ld a,b
        or a
        jr z,.tell
        ld de,(dstep)
        ld hl,AYCOPY+4
        call chip
.tell:  ld hl,AYCOPY+10
.next:  ld a,l
        ld bc,0xFFFD
        out (c),a
        ld b,0xBF
        ld a,(hl)
        out (c),a
        dec l
        jp p,.next
.end:   pop hl
        pop de
        pop bc
        pop af
        ei
        ret
elapsed:
        ld hl,(patience)
        ld a,h
        or l
        ret z
        dec hl
        ld (patience),hl
        ret

; A tone of `sync` for the AY: DE = step, A = width, HL = where its period goes. A step comes every 128 T and the AY counts 32 T,
; so the period is 4 * 65536 / step. Half as wide is half as loud, and that is two volumes less.
chip:   push af
        push hl
        call divide
        add hl,hl               ; to the nearest one
        sbc hl,de
        jr c,.down
        dec bc
.down:  pop hl
        ld a,c
        cpl
        ld (hl),a
        inc l
        ld a,b
        cpl
        ld (hl),a
        srl l
        set 3,l
        pop af
        ld b,18
.half:  dec b
        dec b
        add a,a
        jr nc,.half
        add a,a
        ld a,b
        adc a,0
        cp 16
        jr c,.fits
        ld a,15
.fits:  ld (hl),a
        ret

; BC = 4 * 65536 / DE with all bits turned over, HL = the rest
divide: ld hl,4
        ld a,16
.bit:   add hl,hl
        sbc hl,de
        jr nc,.fits
        add hl,de
.fits:  rl c
        rl b
        dec a
        jr nz,.bit
        ret

; ---------------------------------------------------------------- the player of music.txt, see tools/music.py
; What belongs to place A of the program. A tune that is playing already just goes on. Changes IX.
song:   ld de,songs
        call pick
play:   ld hl,playing
        cp (hl)
        ret z
        ld (hl),a
        inc a
        ret z
        dec a
        ld e,a
        ld hl,tunes
        call entry
        di
        ld a,(hl)
        inc hl
        ld (speed),a
        ld a,1
        ld (mtick),a
        ld ix,voices
        ld b,3
.voice: ld a,(hl)
        inc hl
        ld (ix+V_ORDER),a
        ld a,(hl)
        inc hl
        ld (ix+V_ORDER+1),a
        ld de,nothing
        ld (ix+V_READ),e
        ld (ix+V_READ+1),d
        ld (ix+V_WAIT),1
        ld (ix+V_SHIFT),0
        ld (ix+V_NOTE),128
        inc de
        ld (ix+V_FRAME),e
        ld (ix+V_FRAME+1),d
        ld de,VOICE
        add ix,de
        djnz .voice
        ei
        ret

; HL = word number E of the table HL
entry:  ld d,0
        add hl,de
        add hl,de
        ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        ret

; One fiftieth of a second of the tune, into AYCOPY.
music:  ld a,(quiet)
        or a
        jr nz,.mute
        ld a,(playing)
        inc a
        jr z,.mute
        push ix
        ld a,0x38
        ld (AYCOPY+7),a
        ld hl,mtick
        dec (hl)
        jr nz,.sound
        ld a,(speed)
        ld (hl),a
        ld hl,nextrow
        call .each
.sound: ld hl,frame
        call .each
        pop ix
        ret
.mute:  ld a,0x38
        ld (AYCOPY+7),a
        ld hl,0
        ld (AYCOPY+8),hl
        ld (AYCOPY+9),hl
        ret
.each:  ld ix,voices            ; HL for every voice, C = its register of volume
        ld c,8
        ld a,(speaker)
        or a
        jr nz,.next             ; the speaker has no voice A
.voice: push hl
        push bc
        call .jump
        pop bc
        pop hl
.next:  ld de,VOICE
        add ix,de
        inc c
        ld a,c
        cp 11
        jr nz,.voice
        ret
.jump:  jp (hl)

; The next row of voice IX.
nextrow:
        dec (ix+V_WAIT)
        ret nz
        ld l,(ix+V_READ)
        ld h,(ix+V_READ+1)
.read:  ld a,(hl)
        inc hl
        ld c,a
        and 3
        ld b,a                  ; how many rows
        xor c
        rrca
        rrca
        cp COMMAND
        jr nz,.note
        ld a,b
        or a
        jr z,.pattern
        ld e,(hl)
        inc hl
        dec a
        jr z,.tool
        ld (ix+V_LONG),e
        jr .read
.tool:  push hl
        ld hl,instruments
        call entry
        ld (ix+V_TOOL),l
        ld (ix+V_TOOL+1),h
        pop hl
        jr .read
.pattern:
        ld l,(ix+V_ORDER)
        ld h,(ix+V_ORDER+1)
.next:  ld a,(hl)
        inc hl
        ld e,a
        add a,a
        jr nc,.found
        inc e
        jr z,.again
        ld a,e
        sub PLAIN+1
        ld (ix+V_SHIFT),a
        jr .next
.again: call entry              ; E = 0: back to the beginning
        jr .next
.found: ld (ix+V_ORDER),l
        ld (ix+V_ORDER+1),h
        ld hl,patterns
        call entry
        jr .read
.note:  ld e,a
        ld a,b
        or a
        jr nz,.short
        ld a,(ix+V_LONG)
.short: ld (ix+V_WAIT),a
        ld (ix+V_READ),l
        ld (ix+V_READ+1),h
        ld a,e
        cp HOLD
        ret z
        ld l,(ix+V_TOOL)
        ld h,(ix+V_TOOL+1)
        bit 7,(hl)
        jr nz,.drum             ; it stays where it is
        add a,(ix+V_SHIFT)
.drum:  ld b,a
        ld a,e
        cp REST
        jr nz,.tone
        ld b,128
        ld hl,nothing
.tone:  ld (ix+V_NOTE),b
        inc hl
        ld (ix+V_FRAME),l
        ld (ix+V_FRAME+1),h
        ld (ix+V_AGE),0
        ld (ix+V_NEW),1
        ret

; The next frame of voice IX.
frame:  ld b,AYCOPY/256
        ld a,(ix+V_NOTE)
        sub 128
        jr nz,.on
        ld (bc),a
        ret
.on:    ld l,(ix+V_FRAME)
        ld h,(ix+V_FRAME+1)
        ld a,(hl)
        or a
        jp p,.byte
        and 127                 ; so many bytes back
        ld e,a
        ld d,0
        sbc hl,de
        ld a,(hl)
.byte:  inc hl
        ld d,a
        and 15
        ld (bc),a
        bit 4,d                 ; only voice A has noise
        jr z,.tone
        ld a,0x39
        ld (AYCOPY+7),a
.tone:  bit 5,d
        jr z,.clean
        ld a,(hl)
        inc hl
        ld (AYCOPY+6),a
        ld a,(AYCOPY+7)
        xor 8
        ld (AYCOPY+7),a
.clean: ld e,0
        bit 6,d
        jr z,.same
        ld e,(hl)               ; semitones
        inc hl
.same:  ld (ix+V_FRAME),l
        ld (ix+V_FRAME+1),h
        ld a,(speaker)
        or a
        jr z,.pitch
        ld a,(ix+V_NEW)         ; the speaker plays the plain note, to work out more would be heard
        or a
        ret z
        ld e,0
.pitch: ld a,(ix+V_NOTE)
        add a,e
        add a,12
        ld b,1
.octave:
        sub 12
        jr c,.lowest
        inc b
        jr .octave
.lowest:
        add a,12
        add a,a
        ld hl,periods
        add a,l
        ld l,a
        jr nc,.near
        inc h
.near:  ld a,(hl)
        inc hl
        ld h,(hl)
        ld l,a
        or a
        jr .test
.half:  srl h
        rr l
.test:  djnz .half
        jr nc,.exact
        inc hl
.exact: ld e,(ix+V_TOOL)
        ld d,(ix+V_TOOL+1)
        ld a,(de)               ; so old the note begins to sway
        and 127
        jr z,.steady
        ld e,a
        ld a,(ix+V_AGE)
        inc a
        jr nz,.young
        ld a,248
.young: ld (ix+V_AGE),a
        sub e
        jr c,.steady
        and 7
        ld de,sway
        add a,e
        ld e,a
        jr nc,.there
        inc d
.there: ld a,(de)
        ld b,a
        ld a,l                  ; by a 128th of the period
        add a,a
        ld a,h
        adc a,a
        ld e,a
        ld d,0
        ld a,b
        or a
        jr z,.steady
        jp m,.higher
.lower: add hl,de
        dec a
        jr nz,.lower
        jr .steady
.higher:
        sbc hl,de
        inc a
        jr nz,.higher
.steady:
        ld a,c
        sub 8
        add a,a
        ld c,a
        ld b,AYCOPY/256
        ld a,l
        ld (bc),a
        inc c
        ld a,h
        ld (bc),a
        ret
sway:   db 0,1,2,1,0,-1,-2,-1
nothing: db 4*COMMAND,0,129     ; a pattern with nothing but its end, and an instrument without a sound

; ---------------------------------------------------------------- a tune without the AY
; One frame: an effect comes first, and with the AY that is all. Without it the processor plays the tune until a key goes
; down, with the interrupt off, because even its 0.3 ms would be heard 50 times a second.
; Two tones again, but longer without a break: one pass has 72 T.
tune:   call present            ; there are no rules to catch up with here
        call sync
        ld a,(speaker)
        or a
        ret z
        ld a,(sfxp+1)
        or a
        ret nz
        ld a,(playing)
        inc a
        ret z
        ld hl,ROWS              ; `scan` has to see every key go up first
        ld b,16
        xor a
.keys:  or (hl)
        inc hl
        djnz .keys
        ret nz
        di
        inc a
        ld (voices+VOICE+V_NEW),a
        ld (voices+2*VOICE+V_NEW),a
        ld a,(edge)
        ld (buzz.edge+1),a
.pass:  ld a,(voices+VOICE+V_NEW)
        or a
        jr z,.old
        ld c,2
        call voice
        exx
        xor a
        ld (voices+VOICE+V_NEW),a
.old:   ld a,(AYCOPY+9)
        call voice.width
        ld a,(voices+2*VOICE+V_NEW)
        or a
        jr z,.low
        ld c,4
        call voice
        exx
        xor a
        ld (voices+2*VOICE+V_NEW),a
.low:   ld a,(AYCOPY+10)
        call voice.width
        call buzz4
        xor a
        in a,(0xFE)
        cpl
        and 31
        jr nz,.key
        push hl
        push de
        push bc
        call .step
        call elapsed
        ld a,h                  ; Z = something else has to be shown
        or l
        pop bc
        pop de
        pop hl
        jr nz,.pass
.key:   ei
        ret

; Every microsecond in here is silence in the middle of a tone, so between two rows only the volumes are read.
.step:  ld a,(quiet)
        or a
        jp nz,music
        ld a,(mtick)
        dec a
        jp z,music
        ld (mtick),a
        ld hl,(voices+VOICE+V_FRAME)
        call .volume
        ld (AYCOPY+9),a
        ld (voices+VOICE+V_FRAME),hl
        ld hl,(voices+2*VOICE+V_FRAME)
        call .volume
        ld (AYCOPY+10),a
        ld (voices+2*VOICE+V_FRAME),hl
        ret
.volume:
        ld a,(hl)
        or a
        jp p,.byte
        and 127
        ld e,a
        ld d,0
        sbc hl,de
        ld a,(hl)
.byte:  inc hl
        bit 6,a
        jr z,.plain
        inc hl
.plain: and 15
        ret

; Each set of registers has HL = phase, DE = step, C = width, B = passes. The first of them to use up its passes ends
; the tone. From two zeros that takes 511 passes, then 1: four runs are 1024, 21 ms, and end where they began.
buzz4:  call .two
.two:   call buzz
buzz:   exx
        add hl,de
        ld a,h
        cp c
        sbc a,a
        and 0x10
.edge:  or 0                    ; the colour of the border
        out (0xFE),a
        nop
        dec b
        jr nz,buzz
        ret

; Registers for one tone from AY register C and the next one. DE = 4 * 65536 / period, which turns the phase as fast
; as the AY does, less a tone for the 72 T. The bits come out inverted: it turns backwards, that is all.
voice:  ld h,AYCOPY/256
        ld l,c
        ld e,(hl)
        inc l
        ld d,(hl)
        srl l
        set 3,l
        ld a,(hl)
        push af
        call divide
        ld d,b
        ld e,c
        ld b,a
        ld h,a
        ld l,a
        pop af
.width: add a,a                 ; volume 0-15, at 15 the tone is on for almost half of its period
        add a,a
        add a,a
        ld c,a
        exx
        ret

        include "build/data.inc"
codeend:
