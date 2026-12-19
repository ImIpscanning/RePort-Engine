/* "Orb Warden": original SNES homebrew logic (CC0, written for RePort Engine).
   One file, two builds: PVSnesLib (816-tcc) compiles it into the ROM (main.c #includes it) and RePort's C subset
   compiler turns it into Luau. Plain C subset only; every value fits the 65816 compiler's 16-bit int.
   Screen 32x28 tiles (256x224). BG1 = arena + HUD (rows 0-1), BG2 = a static starfield seen through BG1's empty cells.
   Units: 16 per pixel, 128 per tile. One step() = one 60 Hz frame. Scenes: 0 title menu, 1 play, 2 win, 3 game over.
   Pad: left, right, up, down, A, START. Output for the platform layer: bg1_xy/bg1_pal/bg2_xy (tiles + palettes),
   spr_* (3 sprites) and redraw (bumped when BG1 changes). */
const char arena[832] = {
    1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,2,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,1,1,1,1,0,0,0,0,0,0,0,0,0,0,0,0,1,1,1,1,0,0,0,0,0,1,
    1,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,1,
    1,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,1,1,1,1,1,1,1,1,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,1,1,1,1,1,1,1,1,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,1,
    1,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,0,0,0,0,0,1,
    1,0,0,0,0,0,1,1,1,1,0,0,0,0,0,0,0,0,0,0,0,0,1,1,1,1,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,2,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1
};
const char txt_title[10] = {30,33,18,0,38,17,33,20,21,29};          /* ORB WARDEN */
const char txt_start[5] = {34,35,17,33,35};                          /* START */
const char txt_hard[4] = {24,17,33,20};                              /* HARD */
const char txt_win[7] = {40,30,36,0,38,25,29};                       /* YOU WIN */
const char txt_over[9] = {23,17,28,21,0,30,37,21,33};                /* GAME OVER */

char taken[6];
int scene = 0;
int menu = 0;
int hard = 0;
int px = 1920;
int py = 2048;
int facing = 0;
int e0x = 768;
int e0y = 1152;
int e0dx = 1;
int e0dy = 1;
int e1x = 3072;
int e1y = 2560;
int e1dx = -1;
int e1dy = -1;
int score = 0;
int lives = 3;
int left_orbs = 6;
int hurt_timer = 0;
int start_held = 0;
int a_held = 0;
int ud_held = 0;
int redraw = 0;
int frame = 0;

int orb_index(int tx, int ty) {
    if (ty == 4 && tx == 2) return 0;
    if (ty == 4 && tx == 29) return 1;
    if (ty == 13 && tx == 15) return 2;
    if (ty == 23 && tx == 2) return 3;
    if (ty == 23 && tx == 29) return 4;
    if (ty == 25 && tx == 16) return 5;
    return -1;
}

int arena_at(int tx, int ty) {
    int t = 0;
    int k = 0;
    if (tx < 0 || tx >= 32 || ty < 2 || ty >= 28) return 1;
    t = arena[(ty - 2) * 32 + tx];
    if (t == 2) {
        k = orb_index(tx, ty);
        if (k >= 0 && taken[k]) return 0;
    }
    return t;
}

int wall(int tx, int ty) { return arena_at(tx, ty) == 1; }

int blocked(int x, int y) {
    int l = x / 128;
    int r = (x + 127) / 128;
    int t = y / 128;
    int b = (y + 127) / 128;
    return wall(l, t) || wall(r, t) || wall(l, b) || wall(r, b);
}

void reset_enemies(void) {
    e0x = 768; e0y = 1152; e0dx = 1; e0dy = 1;
    e1x = 3072; e1y = 2560; e1dx = -1; e1dy = -1;
}

void start_game(void) {
    int i = 0;
    while (i < 6) { taken[i] = 0; i++; }
    px = 1920; py = 2048; facing = 0;
    reset_enemies();
    score = 0; lives = 3; left_orbs = 6; hurt_timer = 0;
    hard = menu;
    scene = 1;
    redraw += 1;
}

void move_player(int left, int right, int up, int down) {
    int nx = px + (right - left) * 16;
    int ny = py + (down - up) * 16;
    if (right > left) facing = 0;
    if (left > right) facing = 1;
    if (!blocked(nx, py)) px = nx;
    if (!blocked(px, ny)) py = ny;
}

int enemy_speed(void) {
    if (hard) return 14;
    return 9;
}

void move_enemies(void) {
    int s = enemy_speed();
    int nx = e0x + e0dx * s;
    int ny = e0y + e0dy * s;
    if (blocked(nx, e0y)) e0dx = -e0dx; else e0x = nx;
    if (blocked(e0x, ny)) e0dy = -e0dy; else e0y = ny;
    nx = e1x + e1dx * s;
    ny = e1y + e1dy * s;
    if (blocked(nx, e1y)) e1dx = -e1dx; else e1x = nx;
    if (blocked(e1x, ny)) e1dy = -e1dy; else e1y = ny;
}

int touching(int ex, int ey) {
    int dx = px - ex;
    int dy = py - ey;
    if (dx < 0) dx = -dx;
    if (dy < 0) dy = -dy;
    return dx < 104 && dy < 104;
}

void interact(void) {
    int tx = (px + 64) / 128;
    int ty = (py + 64) / 128;
    int k = 0;
    if (arena_at(tx, ty) == 2) {
        k = orb_index(tx, ty);
        taken[k] = 1; left_orbs -= 1; score += 25; redraw += 1;
        if (left_orbs == 0) { score += lives * 100; scene = 2; redraw += 1; }
    }
    if (hurt_timer > 0) hurt_timer -= 1;
    else if (scene == 1 && (touching(e0x, e0y) || touching(e1x, e1y))) {
        lives -= 1; hurt_timer = 90; redraw += 1;
        if (lives <= 0) { lives = 0; scene = 3; }
        else { px = 1920; py = 2048; }
    }
}

void step(int left, int right, int up, int down, int a, int start) {
    int pressed = start && !start_held;
    int fire = a && !a_held;
    int ud = up || down;
    if (scene == 0) {
        if (ud && !ud_held) { menu = 1 - menu; redraw += 1; }
        if (pressed || fire) start_game();
    } else if (scene == 1) {
        move_player(left, right, up, down);
        move_enemies();
        interact();
    } else if (pressed) {
        scene = 0; redraw += 1;
    }
    start_held = start;
    a_held = a;
    ud_held = ud;
    frame++;
}

int digit_at(int value, int col, int width, int x) {
    int k = width - 1 - (x - col);
    while (k > 0) { value = value / 10; k -= 1; }
    return 7 + value % 10;
}

int hud_at(int x) {
    if (x == 1) return 34;                                   /* S */
    if (x >= 2 && x <= 5) return digit_at(score, 2, 4, x);
    if (x == 8) return 27;                                   /* L */
    if (x == 9) return digit_at(lives, 9, 1, x);
    if (x == 12) return 30;                                  /* O */
    if (x == 13) return digit_at(left_orbs, 13, 1, x);
    if (x == 28) { if (hard) return 24; return 21; }         /* H / E */
    return 0;
}

int bg1_xy(int x, int y) {
    if (scene == 1) {
        if (y == 1) return hud_at(x);
        if (y < 2) return 0;
        return arena_at(x, y);
    }
    if (scene == 0) {
        if (y == 8 && x >= 11 && x < 21) return txt_title[x - 11];
        if (y == 14 && x == 12 && menu == 0) return 6;
        if (y == 16 && x == 12 && menu == 1) return 6;
        if (y == 14 && x >= 14 && x < 19) return txt_start[x - 14];
        if (y == 16 && x >= 14 && x < 18) return txt_hard[x - 14];
        return 0;
    }
    if (y == 1) return hud_at(x);
    if (scene == 2 && y == 13 && x >= 12 && x < 19) return txt_win[x - 12];
    if (scene == 3 && y == 13 && x >= 11 && x < 20) return txt_over[x - 11];
    return 0;
}

int bg1_pal(int x, int y) {
    int t = bg1_xy(x, y);
    if (t == 1) return 0;
    if (t == 2) return 2;
    return 3;
}

/* BG2: a fixed starfield (palette 1), visible wherever BG1 is empty */
int bg2_xy(int x, int y) {
    if ((x * 7 + y * 13) % 11 == 0) return 3;
    return 0;
}

int bg_at(int i) { return bg1_xy(i % 32, i / 32); }

int get_x(void) { return px; }
int get_y(void) { return py; }
int get_scene(void) { return scene; }
int get_menu(void) { return menu; }
int get_score(void) { return score; }
int get_lives(void) { return lives; }
int get_orbs(void) { return left_orbs; }
int get_e0x(void) { return e0x; }
int get_e1y(void) { return e1y; }
int get_hurt(void) { return hurt_timer; }
int get_frame(void) { return frame; }
int get_redraw(void) { return redraw; }
int spr_on(int i) {
    if (scene != 1) return 0;
    if (i == 0 && hurt_timer > 0 && (hurt_timer / 4) % 2 == 1) return 0;
    return 1;
}
int spr_x(int i) {
    if (i == 1) return e0x / 16;
    if (i == 2) return e1x / 16;
    return px / 16;
}
int spr_y(int i) {
    if (i == 1) return e0y / 16;
    if (i == 2) return e1y / 16;
    return py / 16;
}
int spr_tile(int i) { if (i == 0) return 4; return 5; }
int spr_pal(int i) { if (i == 0) return 0; return 1; }
int spr_flip(int i) {
    if (i == 1) return e0dx < 0;
    if (i == 2) return e1dx < 0;
    return facing;
}
