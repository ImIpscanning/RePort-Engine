/* Game Boy platform layer for "Lantern Hop" (CC0). Hardware I/O only: joypad in, tilemap + 2 sprites out.
   All game rules live in game.c. Build: tools\gbdk\bin\lcc -Wl-j -Wm-yn"LANTERNHOP" -o build\lantern.gb main.c
   Frame order: wait for VBlank, push the previous step's picture (changed tiles + sprites), read the pad, step(). */
#include <gb/gb.h>
#include "tiles.h"
#include "game.c"

unsigned char shadow[360];

void push_frame(void) {
    unsigned int i;
    unsigned char t;
    for (i = 0; i < 360; i++) {
        t = bg[i];
        if (t != shadow[i]) {
            shadow[i] = t;
            set_bkg_tile_xy(i % 20, i / 20, t);
        }
    }
    for (i = 0; i < 2; i++) {
        if (spr_on(i)) move_sprite(i, spr_x(i) + 8, spr_y(i) + 16);
        else move_sprite(i, 0, 0);
    }
}

void main(void) {
    unsigned int i;
    unsigned char j;
    DISPLAY_OFF;
    BGP_REG = 0xE4;   /* colour index n -> shade n */
    OBP0_REG = 0xE4;  /* sprite index 0 is transparent */
    set_bkg_data(0, TILE_COUNT, tile_data);
    set_sprite_data(0, TILE_COUNT, tile_data);
    for (i = 0; i < 360; i++) { shadow[i] = 0; set_bkg_tile_xy(i % 20, i / 20, 0); }
    set_sprite_tile(0, 4);
    set_sprite_tile(1, 5);
    SHOW_BKG;
    SHOW_SPRITES;
    DISPLAY_ON;
    while (1) {
        wait_vbl_done();
        push_frame();
        j = joypad();
        step((j & J_LEFT) ? 1 : 0, (j & J_RIGHT) ? 1 : 0, (j & J_A) ? 1 : 0, (j & J_START) ? 1 : 0);
    }
}
