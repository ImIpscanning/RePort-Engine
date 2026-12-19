/* Desktop driver for game.c (CC0): one "left right up down a start" line per step on stdin, no output.
   Used only to measure line/branch coverage of game.c with clang/llvm-cov (scripts/gb_evidence.py). After every step it
   also calls the output functions the platform layer and the Roblox host call (both layers, palettes, sprites). */
#include <stdio.h>
#include "game.c"
int main(void) {
    int l, r, u, d, a, s, i, sink = 0;
    while (scanf("%d %d %d %d %d %d", &l, &r, &u, &d, &a, &s) == 6) {
        step(l, r, u, d, a, s);
        for (i = 0; i < 896; i++) sink += bg1_xy(i % 32, i / 32) + bg1_pal(i % 32, i / 32) + bg2_xy(i % 32, i / 32) + bg_at(i);
        for (i = 0; i < 3; i++) sink += spr_on(i) + spr_x(i) + spr_y(i) + spr_tile(i) + spr_pal(i) + spr_flip(i);
        sink += get_redraw() + get_frame();
    }
    return sink == -1;
}
