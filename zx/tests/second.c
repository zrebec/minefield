// A second Spectrum 48K, from other people: the emulator "chips" by Andre Weissflog, ticked clock by clock.
// It hears the WAV through the EAR socket like the real machine from a tape recorder, somebody types LOAD "" and plays.
//   second <48.rom> <game.wav> <keys.txt> > screens.bin      keys.txt: one line a key: <key> <frames down> <frames up>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHIPS_IMPL
#include "chips_common.h"
#include "mem.h"
#include "z80.h"
#include "kbd.h"
#include "clk.h"
#include "beeper.h"
#include "ay38910.h"
#include "zx.h"

enum { FRAME = 69888, HZ = 3500000 };
// half-rows of the keyboard, first the key at the edge: ^ is CAPS SHIFT, $ SYMBOL SHIFT, e ENTER, _ SPACE
static const char *ROWS[8] = {"^ZXCV", "ASDFG", "QWERT", "12345", "09876", "POIUY", "eLKJH", "_$MNB"};
static zx_t zx;
static const char *held = "";
static uint8_t *wave;
static size_t samples, rate;
static uint64_t now, started;
static bool playing, level;

static uint8_t *file(const char *name, size_t *size) {
    FILE *f = fopen(name, "rb");
    if (!f) { perror(name); exit(1); }
    fseek(f, 0, SEEK_END);
    *size = (size_t)ftell(f);
    rewind(f);
    uint8_t *data = malloc(*size + 1);
    if (fread(data, 1, *size, f) != *size) exit(1);
    data[*size] = 0;
    fclose(f);
    return data;
}

static void run(uint64_t ticks) {
    uint64_t pins = zx.pins;
    for (uint64_t end = now + ticks; now < end; now++) {
        pins = _zx_tick(&zx, pins);
        if ((pins & Z80_IORQ) && (pins & Z80_RD) && !(pins & Z80_A0)) {     // the ULA is read: keyboard and EAR
            uint8_t high = (uint8_t)(Z80_GET_ADDR(pins) >> 8), data = 0xFF;
            for (int row = 0; row < 8; row++)
                if (!(high >> row & 1))
                    for (int bit = 0; bit < 5; bit++)
                        if (strchr(held, ROWS[row][bit])) data &= (uint8_t)~(1 << bit);
            if (playing) {
                size_t at = (size_t)((now - started) * rate / HZ);
                if (at >= samples) playing = false;
                else if (wave[at] > 140) level = true;              // the socket has some hysteresis
                else if (wave[at] < 116) level = false;
            }
            if (!level) data &= (uint8_t)~0x40;
            Z80_SET_DATA(pins, data);
        }
    }
    zx.pins = pins;
}

static void press(const char *key, int down, int up) {
    held = key;
    run((uint64_t)down * FRAME);
    held = "";
    run((uint64_t)up * FRAME);
}

int main(int argc, char **argv) {
    size_t size;
    if (argc != 4) return 2;
    uint8_t *rom = file(argv[1], &size), *wav = file(argv[2], &samples);
    zx_init(&zx, &(zx_desc_t){.type = ZX_TYPE_48K, .roms.zx48k = {.ptr = rom, .size = 0x4000}});
    rate = *(uint32_t *)(wav + 24);                                 // 8 bits, mono, the usual header
    wave = wav + 44;
    samples -= 44;
    run(3ull * HZ);                                                 // the ROM tests the memory
    press("J", 5, 10);                                              // LOAD
    press("$P", 5, 10);                                             // "
    press("$P", 5, 10);
    press("e", 5, 10);
    started = now;
    playing = true;
    while (playing) run(FRAME);
    run(1ull * HZ);
    fwrite(zx.ram[0], 1, 6912, stdout);                             // the title
    fwrite(zx.ram[1], 1, 0x8000, stdout);                           // and what is in the memory above it, for the test
    char key[16];
    int down, up;
    FILE *keys = fopen(argv[3], "r");
    while (keys && fscanf(keys, "%15s %d %d", key, &down, &up) == 3) {
        press(key, down, up);
        fwrite(zx.ram[0], 1, 6912, stdout);
    }
    return 0;
}
