/* Desktop driver for game.c (CC0): one "left right a start" line per step on stdin, no output.
   Used only to measure line/branch coverage of game.c with clang/llvm-cov (scripts/gb_evidence.py). */
#include <stdio.h>
#include "game.c"
int main(void) {
    int l, r, a, s;
    while (scanf("%d %d %d %d", &l, &r, &a, &s) == 4) step(l, r, a, s);
    return 0;
}
