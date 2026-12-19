/* Desktop driver for game.c (CC0): one "left right a start" line per step on stdin, no output.
   Used only to measure line/branch coverage of game.c with clang/llvm-cov (scripts/gb_evidence.py). After every step it
   also calls the output functions the platform layer and the Roblox host call (whole screen, palettes, sprites). */
#include <stdio.h>
#include "game.c"
int main(void) {
    int l, r, a, s, i, sink = 0;
    while (scanf("%d %d %d %d", &l, &r, &a, &s) == 4) {
        step(l, r, a, s);
        for (i = 0; i < 960; i++) sink += bg_at(i);
        for (i = 0; i < 240; i++) sink += pal_at(i);
        for (i = 0; i < 2; i++) sink += spr_on(i) + spr_x(i) + spr_y(i) + spr_tile(i) + spr_pal(i) + spr_flip(i);
        sink += get_redraw() + get_dirty() + get_frame();
    }
    return sink == -1;
}
