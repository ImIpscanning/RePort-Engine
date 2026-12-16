/* State-probe driver for Case A (original, CC0): same game core as main.c, but prints the intermediate state too:
   x y score vx vy on_ground frame gem_taken per frame. Built as build/platformer_state.exe; used only as a test oracle. */
#include <stdio.h>
#include "../platformer/game.c"
int main(void) {
    int l, r, j;
    while (scanf("%d %d %d", &l, &r, &j) == 3) {
        step(l, r, j);
        printf("%d %d %d %d %d %d %d %d\n", px, py, score, vx, vy, on_ground, frame, gem_taken);
    }
    return 0;
}
