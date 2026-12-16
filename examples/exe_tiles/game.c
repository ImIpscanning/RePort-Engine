/* RePort Engine Case A2 "exe_tiles": original tile game with embedded graphics (CC0, written for this project).
   Screen 128x96 px of palette indices, 8x8 tiles, 16x12 tile level. Positions in 1/16 px. One step() = one 60 Hz frame.
   render() draws the frame into fb[]; fbhash() is a test probe over fb[] (kept in the game so the binary carries it). */
const int palette[8] = {
    0x6CA0DC, 0x2B1D0E, 0x8B5A2B, 0x3FA34D, 0xF2C230, 0xE04B3A, 0xFFFFFF, 0x101018
};

/* tile graphics: 4 tiles x 64 pixels (0 empty, 1 brick, 2 grass, 3 coin) */
const int tiles[256] = {
    0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0,
    2, 2, 2, 2, 2, 2, 2, 1,
    2, 2, 2, 2, 2, 2, 2, 1,
    2, 2, 2, 2, 2, 2, 2, 1,
    1, 1, 1, 1, 1, 1, 1, 1,
    2, 2, 2, 1, 2, 2, 2, 2,
    2, 2, 2, 1, 2, 2, 2, 2,
    2, 2, 2, 1, 2, 2, 2, 2,
    1, 1, 1, 1, 1, 1, 1, 1,
    3, 3, 3, 3, 3, 3, 3, 3,
    3, 3, 3, 3, 3, 3, 3, 3,
    3, 2, 3, 3, 3, 2, 3, 3,
    2, 2, 2, 2, 2, 2, 2, 2,
    2, 2, 1, 2, 2, 2, 2, 2,
    2, 2, 2, 2, 2, 2, 2, 2,
    2, 2, 2, 2, 2, 1, 2, 2,
    2, 2, 2, 2, 2, 2, 2, 2,
    0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 4, 4, 4, 4, 0, 0,
    0, 4, 4, 6, 6, 4, 4, 0,
    0, 4, 4, 6, 6, 4, 4, 0,
    0, 4, 4, 4, 4, 4, 4, 0,
    0, 4, 4, 4, 4, 4, 4, 0,
    0, 0, 4, 4, 4, 4, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0
};

/* player sprite, 0 = transparent */
const int hero[64] = {
    0, 0, 7, 7, 7, 7, 0, 0,
    0, 7, 5, 5, 5, 5, 7, 0,
    7, 5, 6, 5, 5, 6, 5, 7,
    7, 5, 5, 5, 5, 5, 5, 7,
    7, 5, 7, 7, 7, 7, 5, 7,
    0, 7, 5, 5, 5, 5, 7, 0,
    0, 7, 7, 0, 0, 7, 7, 0,
    7, 7, 0, 0, 0, 0, 7, 7
};

/* level: 16 x 12 tiles */
const int level[192] = {
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 3, 0, 0, 0, 0, 0, 0, 0, 0, 3, 0, 0,
    0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 0, 0, 0, 3,
    2, 2, 2, 2, 2, 2, 2, 0, 0, 2, 2, 2, 2, 2, 2, 2,
    1, 1, 1, 1, 1, 1, 1, 0, 0, 1, 1, 1, 1, 1, 1, 1
};

int taken[192];
int fb[12288];
int px = 128;
int py = 1152;
int vx = 0;
int vy = 0;
int on_ground = 0;
int score = 0;
int frame = 0;

int solid(int tx, int ty) {
    if (tx < 0 || tx >= 16) return 1;
    if (ty < 0) return 0;
    if (ty >= 12) return 0;
    int t = level[ty * 16 + tx];
    return t == 1 || t == 2;
}

int hit(int x, int y) {
    return solid(x / 128, y / 128) || solid((x + 127) / 128, y / 128)
        || solid(x / 128, (y + 127) / 128) || solid((x + 127) / 128, (y + 127) / 128);
}

void collect(int x, int y) {
    int tx = x / 128;
    int ty = y / 128;
    if (tx < 0 || tx >= 16 || ty < 0 || ty >= 12) return;
    int i = ty * 16 + tx;
    if (level[i] == 3 && !taken[i]) { taken[i] = 1; score += 10; }
}

void step(int left, int right, int jump) {
    vx = (right - left) * 16;
    if (jump && on_ground) vy = -56;
    vy += 3;
    if (vy > 64) vy = 64;
    int dx = (vx > 0) - (vx < 0);
    if (!hit(px + vx, py)) px += vx;
    else { while (!hit(px + dx, py)) px += dx; }
    int dy = (vy > 0) - (vy < 0);
    on_ground = 0;
    if (!hit(px, py + vy)) py += vy;
    else {
        while (!hit(px, py + dy)) py += dy;
        if (vy > 0) on_ground = 1;
        vy = 0;
    }
    collect(px, py); collect(px + 127, py); collect(px, py + 127); collect(px + 127, py + 127);
    if (py > 1664) { px = 128; py = 1152; vy = 0; vx = 0; }
    frame++;
}

void render(void) {
    for (int ty = 0; ty < 12; ty++) {
        for (int tx = 0; tx < 16; tx++) {
            int t = level[ty * 16 + tx];
            if (t == 3 && taken[ty * 16 + tx]) t = 0;
            for (int i = 0; i < 64; i++) fb[(ty * 8 + i / 8) * 128 + tx * 8 + i % 8] = tiles[t * 64 + i];
        }
    }
    int sx = px / 16;
    int sy = py / 16;
    for (int i = 0; i < 64; i++) {
        int c = hero[i];
        int x = sx + i % 8;
        int y = sy + i / 8;
        if (c != 0 && x >= 0 && x < 128 && y >= 0 && y < 96) fb[y * 128 + x] = c;
    }
}

int fbhash(void) {
    render();
    int h = 0;
    for (int i = 0; i < 12288; i++) h = (h * 31 + fb[i] + 1) % 1000003;
    return h;
}

int get_x(void) { return px; }
int get_y(void) { return py; }
int get_vx(void) { return vx; }
int get_vy(void) { return vy; }
int get_ground(void) { return on_ground; }
int get_score(void) { return score; }
int get_frame(void) { return frame; }
int get_pixel(int i) { return fb[i]; }
int get_color(int i) { return palette[i]; }
