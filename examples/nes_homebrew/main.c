/* NES platform layer for "Ember Run" (CC0). Hardware I/O only: joypad in; nametable, attributes, palettes and 2 sprites
   out. All game rules live in game.c. Build (in this folder):
     ..\..\tools\gbdk\bin\lcc -mmos6502:nes -Wl-j -o build\ember.nes main.c
   Frame order: wait for VBlank, push the previous step's picture, read the pad, step().
   A full redraw (scene or room change) turns the display off while the 960 tiles and 240 palettes are written. */
#include <gbdk/platform.h>
#include "tiles.h"
#include "game.c"

const unsigned char bg_pal[16] = {0x21, 0x30, 0x27, 0x17, 0x21, 0x29, 0x17, 0x07, 0x21, 0x28, 0x38, 0x07, 0x21, 0x30, 0x10, 0x0F};
const unsigned char spr_pals[16] = {0x21, 0x16, 0x36, 0x0F, 0x21, 0x1A, 0x2A, 0x0F, 0x21, 0x16, 0x36, 0x0F, 0x21, 0x16, 0x36, 0x0F};
unsigned char row[32];
int hud_score = -1;
int hud_lives = -1;
int hud_got = -1;
unsigned char att[64];
int seen_redraw = -1;

void full_redraw(void) {
    unsigned char x, y;
    DISPLAY_OFF;
    for (y = 0; y < 30; y++) {
        for (x = 0; x < 32; x++) row[x] = bg_xy(x, y);
        set_bkg_tiles(0, y, 32, 1, row);
    }
    /* GBDK takes the hardware attribute layout: one byte per 32x32 area, 2 bits per 16x16 quadrant (TL, TR, BL, BR) */
    for (x = 0; x < 64; x++) att[x] = 0;
    for (y = 0; y < 15; y++)
        for (x = 0; x < 16; x++)
            att[(y >> 1) * 8 + (x >> 1)] |= pal_xy(x, y) << ((((y & 1) << 1) | (x & 1)) << 1);
    set_bkg_attributes_nes16x16(0, 0, 16, 15, att);
    hud_score = score; hud_lives = lives; hud_got = got;
    DISPLAY_ON;
}

void push_frame(void) {
    unsigned char x;
    int d;
    if (redraw != seen_redraw) { seen_redraw = redraw; full_redraw(); }
    d = dirty_cell;
    if (d >= 0) set_bkg_tile_xy(d % 32, d / 32, bg_at(d));
    if (score != hud_score || lives != hud_lives || got != hud_got) {  /* HUD digits are slow to compute on a 6502 */
        hud_score = score; hud_lives = lives; hud_got = got;
        for (x = 2; x < 16; x++) row[x] = bg_xy(x, 1);
        set_bkg_tiles(2, 1, 14, 1, row + 2);
    }
    for (x = 0; x < 2; x++) {
        if (spr_on(x)) {
            set_sprite_tile(x, spr_tile(x));
            set_sprite_prop(x, spr_pal(x) | (spr_flip(x) ? S_FLIPX : 0));
            move_sprite(x, spr_x(x), spr_y(x) + DEVICE_SPRITE_PX_OFFSET_Y);  /* the PPU draws a sprite one line below its OAM Y */
        } else move_sprite(x, 0, 240);
    }
}

void main(void) {
    unsigned char j;
    DISPLAY_OFF;
    set_bkg_palette(0, 4, bg_pal);
    set_sprite_palette(0, 4, spr_pals);
    set_bkg_data(0, TILE_COUNT, tile_data);
    set_sprite_data(0, TILE_COUNT, tile_data);
    SHOW_LEFT_COLUMN;
    SHOW_BKG;
    SHOW_SPRITES;
    DISPLAY_ON;
    while (1) {
        vsync();
        push_frame();
        j = joypad();
        step((j & J_LEFT) ? 1 : 0, (j & J_RIGHT) ? 1 : 0, (j & J_A) ? 1 : 0, (j & J_START) ? 1 : 0);
    }
}
