/* SNES platform layer for "Orb Warden" (CC0). Hardware I/O only: pad in; BG1/BG2 tilemaps, CGRAM and 3 sprites out.
   All game rules live in game.c. Build: python examples/snes_homebrew/build.py  (PVSnesLib 4.8.0, LoROM, no make).
   Mode 1: BG1 (arena + HUD) over BG2 (starfield), both 4bpp from the same tile set; 8x8 sprites on top.
   Frame order: wait for VBlank, push the previous step's picture, read the pad, step(). When BG1 changes (redraw) the
   map is rebuilt in RAM and DMA'd in the next VBlank. */
#include <snes.h>
#include "gfx.h"
#include "game.c"

unsigned short map1[1024];
unsigned short map2[1024];
int seen_redraw = -1;
int pending = 0;

void build_bg1(void) {
    unsigned short x, y;
    for (y = 0; y < 28; y++)
        for (x = 0; x < 32; x++)
            map1[y * 32 + x] = bg1_xy(x, y) | (bg1_pal(x, y) << 10);
}

void push_frame(void) {
    unsigned short i;
    if (pending) { dmaCopyVram((u8 *)map1, 0x6000, 2048); pending = 0; }
    for (i = 0; i < 3; i++) {
        if (spr_on(i)) {
            oamSet(i * 4, spr_x(i), spr_y(i) - 1, 3, spr_flip(i), 0, spr_tile(i), spr_pal(i));
            oamSetVisible(i * 4, OBJ_SHOW);
        } else oamSetVisible(i * 4, OBJ_HIDE);
    }
}

int main(void) {
    unsigned short x, y, k;
    setScreenOff();
    bgInitTileSet(0, (u8 *)tile_data, (u8 *)cgram_data, 0, TILE_COUNT * 32, 256, BG_16COLORS, 0x0000);
    bgSetGfxPtr(1, 0x0000);
    dmaCopyCGram((u8 *)cgram_data, 0, 512);
    bgSetMapPtr(0, 0x6000, SC_32x32);
    bgSetMapPtr(1, 0x6400, SC_32x32);
    for (y = 0; y < 32; y++)
        for (x = 0; x < 32; x++) {
            map1[y * 32 + x] = 0;
            map2[y * 32 + x] = bg2_xy(x, y) | (1 << 10);
        }
    dmaCopyVram((u8 *)map2, 0x6400, 2048);
    oamInitGfxSet((u8 *)tile_data, TILE_COUNT * 32, (u8 *)cgram_data + 256, 256, 0, 0x4000, OBJ_SIZE8_L16);
    dmaCopyCGram((u8 *)cgram_data, 0, 512);
    setMode(BG_MODE1, 0);
    bgSetDisable(2);
    setScreenOn();
    while (1) {
        WaitForVBlank();
        push_frame();
        if (redraw != seen_redraw) { seen_redraw = redraw; build_bg1(); pending = 1; }
        k = padsCurrent(0);
        step((k & KEY_LEFT) ? 1 : 0, (k & KEY_RIGHT) ? 1 : 0, (k & KEY_UP) ? 1 : 0, (k & KEY_DOWN) ? 1 : 0,
             (k & KEY_A) ? 1 : 0, (k & KEY_START) ? 1 : 0);
    }
    return 0;
}
