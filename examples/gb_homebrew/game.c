/* "Lantern Hop": original Game Boy homebrew logic (CC0, written for RePort Engine).
   One file, two builds: GBDK-2020 compiles it into the ROM (main.c #includes it) and RePort's C subset compiler turns
   it into Luau. Plain C subset only (no pointers/structs/unsigned); every value stays inside SDCC's 16-bit int.
   Units: 16 per pixel, 128 per 8x8 tile. Screen 20x18 tiles; row 0 is the HUD. One step() = one 60 Hz frame.
   Scenes: 0 title, 1 play, 2 win, 3 game over. Tile ids: see tiles.h. */
const char level0[360] = {
    0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,2,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,1,1,1,1,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,2,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,1,1,1,1,1,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,1,1,1,1,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,2,0,0,0,0,0,0,0,0,0,0,0,3,1,
    1,1,1,1,1,1,1,1,1,0,0,1,1,1,1,1,1,1,1,1
};
const char txt_title[11] = {22,16,24,29,18,27,24,0,20,25,26};   /* LANTERN HOP */
const char txt_press[11] = {26,27,18,28,28,0,28,29,16,27,29};   /* PRESS START */
const char txt_win[7] = {33,25,30,0,32,21,24};                  /* YOU WIN */
const char txt_over[9] = {19,16,23,18,0,25,31,18,27};           /* GAME OVER */

char level[360];
char bg[360];
int scene = 0;
int px = 256;
int py = 1920;
int vx = 0;
int vy = 0;
int ground = 0;
int ex = 1792;
int ey = 2048;
int edir = 1;
int alive = 1;
int score = 0;
int lives = 3;
int coins_left = 4;
int start_held = 0;
int frame = 0;

int solid(int tx, int ty) {
    if (tx < 0 || tx >= 20) return 1;
    if (ty < 0 || ty >= 18) return 0;
    return level[ty * 20 + tx] == 1;
}

int hit(int x, int y) {
    if (y < 0) return 0;
    return solid(x / 128, y / 128) || solid((x + 127) / 128, y / 128)
        || solid(x / 128, (y + 127) / 128) || solid((x + 127) / 128, (y + 127) / 128);
}

void put_digits(int col, int value, int width) {
    int i = width - 1;
    while (i >= 0) {
        bg[col + i] = 6 + value % 10;
        value = value / 10;
        i -= 1;
    }
}

void clear_bg(void) {
    int i = 0;
    while (i < 360) { bg[i] = 0; i++; }
}

void draw_hud(void) {
    bg[0] = 28; put_digits(1, score, 4);
    bg[6] = 22; put_digits(7, lives, 1);
    bg[9] = 17; put_digits(10, coins_left, 1);
}

void draw_title(void) {
    int i = 0;
    clear_bg();
    while (i < 11) { bg[6 * 20 + 4 + i] = txt_title[i]; bg[10 * 20 + 4 + i] = txt_press[i]; i++; }
    i = 0;
    while (i < 20) { bg[17 * 20 + i] = 1; i++; }
}

void draw_end(int won) {
    int i = 0;
    clear_bg();
    draw_hud();
    if (won) { while (i < 7) { bg[8 * 20 + 6 + i] = txt_win[i]; i++; } }
    else { while (i < 9) { bg[8 * 20 + 5 + i] = txt_over[i]; i++; } }
}

void respawn(void) { px = 256; py = 1920; vx = 0; vy = 0; ground = 0; }

void start_game(void) {
    int i = 0;
    while (i < 360) { level[i] = level0[i]; bg[i] = level0[i]; i++; }
    respawn();
    ex = 1792; edir = 1; alive = 1;
    score = 0; lives = 3; coins_left = 4;
    scene = 1;
    draw_hud();
}

void hurt(void) {
    lives -= 1;
    if (lives <= 0) { lives = 0; scene = 3; draw_end(0); }
    else respawn();
}

void move_player(int left, int right, int jump) {
    int nx = 0; int ny = 0;
    vx = (right - left) * 16;
    if (jump && ground) vy = -68;
    vy += 4;
    if (vy > 96) vy = 96;
    nx = px + vx;
    if (vx != 0 && hit(nx, py)) {
        if (vx > 0) px = ((nx + 127) / 128) * 128 - 128;
        else px = (nx / 128 + 1) * 128;
    } else px = nx;
    ny = py + vy;
    ground = 0;
    if (hit(px, ny)) {
        if (vy > 0) { py = ((ny + 127) / 128) * 128 - 128; ground = 1; }
        else py = (ny / 128 + 1) * 128;
        vy = 0;
    } else py = ny;
}

void move_enemy(void) {
    int nx = ex + edir * 8;
    int front = nx / 128;
    if (edir > 0) front = (nx + 127) / 128;
    if (solid(front, 16) || !solid(front, 17)) edir = -edir;
    else ex = nx;
}

void interact(void) {
    int cell = ((py + 64) / 128) * 20 + (px + 64) / 128;
    int dx = px - ex;
    int dy = py - ey;
    if (cell >= 0 && cell < 360 && level[cell] == 2) {
        level[cell] = 0; bg[cell] = 0; coins_left -= 1; score += 10;
    }
    if (dx < 0) dx = -dx;
    if (dy < 0) dy = -dy;
    if (alive && dx < 128 && dy < 128) {
        if (vy > 0 && py < ey - 48) { alive = 0; vy = -48; score += 50; }
        else hurt();
    }
    if (scene == 1 && cell >= 0 && cell < 360 && level[cell] == 3 && coins_left == 0) {
        score += 100; scene = 2; draw_end(1);
    }
    if (scene == 1 && py > 2304) hurt();
    if (scene == 1) draw_hud();
}

void step(int left, int right, int jump, int start) {
    int pressed = start && !start_held;
    if (scene == 0 && frame == 0) draw_title();
    if (scene == 1) {
        move_player(left, right, jump);
        if (alive) move_enemy();
        interact();
    } else if (pressed) {
        if (scene == 0) start_game();
        else { scene = 0; draw_title(); }
    }
    start_held = start;
    frame++;
}

int get_x(void) { return px; }
int get_y(void) { return py; }
int get_vy(void) { return vy; }
int get_scene(void) { return scene; }
int get_score(void) { return score; }
int get_lives(void) { return lives; }
int get_coins(void) { return coins_left; }
int get_ex(void) { return ex; }
int get_alive(void) { return alive; }
int get_frame(void) { return frame; }
int bg_at(int i) { return bg[i]; }
int spr_on(int i) {
    if (scene != 1) return 0;
    if (i == 1) return alive;
    return 1;
}
int spr_x(int i) { if (i == 1) return ex / 16; return px / 16; }
int spr_y(int i) { if (i == 1) return ey / 16; return py / 16; }
int spr_tile(int i) { return 4 + i; }
