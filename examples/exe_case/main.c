/* Case A driver: our own platformer core (examples/platformer/game.c) built as a Windows console EXE.
   Reads input frames "l r j" from stdin, prints x y score per frame. Original, CC0. */
#include <stdio.h>
#include "../platformer/game.c"
int main(void) {
    int l, r, j;
    while (scanf("%d %d %d", &l, &r, &j) == 3) { step(l, r, j); printf("%d %d %d\n", get_x(), get_y(), get_score()); }
    return 0;
}
