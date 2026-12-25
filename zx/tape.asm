; Loads the picture and the game with stripes of its own: black and magenta under the tone, cyan and yellow under the data.
; Only the TZX and the WAV have it, see tools/build.py. The TAP is loaded by the ROM.
; Syntax: sjasmplus and tools/zxasm.py.
;
; It lies in a REM of the BASIC program. A loader has to count time, so it must not run below 0x8000, where the ULA
; slows it down. That is why it first moves to 0xE800: nothing is loaded there and the game overwrites it at its start.

        include "build/tape.inc"        ; LENGTH, bytes of the game

HOME    equ 0xE800

        org 0
move:   ld hl,.end              ; USR leaves its own address in BC
        add hl,bc
        ld de,HOME
        ld bc,SIZE
        ldir
        jp HOME
.end:
        org HOME
loader: ld ix,0x4000
        ld de,6912
        call block
.game:  ld ix,0x8000
        ld de,LENGTH
        call block
        jp 0x8000

block:  call bytes
        ret c
        rst 8
        db 0x1A                 ; R Tape loading error

; LD-BYTES of the ROM at 0x0556 with other colours. DE bytes with the flag 0xFF go to IX. Carry = all is well.
; C holds the level that was heard last in bit 5 and the colour of the border in bits 0-2.
TONE    equ 0                   ; black, and with every edge the other one: 0 xor 3 = magenta
OTHER   equ 3
DATA    equ 5                   ; from the tone to the data: 0 xor 5 = cyan, and 5 xor 3 = yellow

bytes:  inc d                   ; resets the zero flag, which says that the flag byte is still to come
        ex af,af'
        dec d
        di
        ld a,8+TONE
        out (0xFE),a
        ld hl,0x053F            ; the ROM gives the border back and looks at BREAK
        push hl
        in a,(0xFE)
        rra
        and 0x20
        or TONE
        ld c,a
        cp a
.break: ret nz
.start: call edge
        jr nc,.break
        ld hl,0x0415            ; a second later there must still be a tone
.wait:  djnz .wait
        dec hl
        ld a,h
        or l
        jr nz,.wait
        call edges
        jr nc,.break
.tone:  ld b,0x9C
        call edges
        jr nc,.break
        ld a,0xC6
        cp b
        jr nc,.start
        inc h
        jr nz,.tone
.sync:  ld b,0xC9
        call edge
        jr nc,.break
        ld a,b
        cp 0xD4
        jr nc,.sync
        call edge
        ret nc
        ld a,c
        xor DATA
        ld c,a
        ld h,0                  ; parity
        ld b,0xB0
        jr .marker
.loop:  ex af,af'
        jr nz,.flag
        ld (ix+0),l
        inc ix
        dec de
        jr .next
.flag:  ld a,l
        inc a                   ; 0xFF, or it is not a block of ours
        ret nz
.next:  ex af,af'
        ld b,0xB2
.marker: ld l,1
.bits:  call edges
        ret nc
        ld a,0xCB
        cp b
        rl l
        ld b,0xB0
        jp nc,.bits
        ld a,h
        xor l
        ld h,a
        ld a,d
        or e
        jr nz,.loop
        ld a,h
        cp 1
        ret

edges:  call edge
        ret nc
edge:   ld a,0x16
.delay: dec a
        jr nz,.delay
        and a
.hear:  inc b
        ret z                   ; too long
        ld a,0x7F
        in a,(0xFE)
        rra
        ret nc                  ; SPACE
        xor c
        and 0x20
        jr z,.hear
        ld a,c
        xor 0x20+OTHER
        ld c,a
        and 7
        or 8
        out (0xFE),a
        scf
        ret
last:
SIZE    equ last-HOME
