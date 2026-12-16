/* Case A2 driver (original, CC0): one "l r j" line per frame on stdin; prints
   "x y score fbhash vx vy ground" per frame. With --fb, prints the final framebuffer (palette indices) as one line. */
#include <stdio.h>
#include <string.h>
#include "game.c"
int main(int argc, char **argv) {
    int l, r, j;
    while (scanf("%d %d %d", &l, &r, &j) == 3) {
        step(l, r, j);
        printf("%d %d %d %d %d %d %d\n", get_x(), get_y(), get_score(), fbhash(), get_vx(), get_vy(), get_ground());
    }
    if (argc > 1 && strcmp(argv[1], "--fb") == 0) {
        render();
        for (int i = 0; i < 12288; i++) printf("%d%c", get_pixel(i), i == 12287 ? '\n' : ' ');
    }
    return 0;
}
