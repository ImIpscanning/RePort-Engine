/* RePort Engine Test A: original retro platformer core (CC0, written for this project).
   Fixed-point: 256 units = 1 tile = 16 px. One call to step() = one 60 Hz frame. */
int px = 512;
int py = 2048;
int vx = 0;
int vy = 0;
int on_ground = 0;
int frame = 0;
int score = 0;
int gem_taken = 0;

int solid(int tx, int ty) {
    if (tx < 0 || tx >= 40) return 1;
    if (ty >= 12 && !(tx >= 20 && tx <= 22)) return 1;
    if (ty == 9 && tx >= 6 && tx <= 10) return 1;
    return 0;
}

int hit(int x, int y) {
    return solid(x / 256, y / 256) || solid((x + 191) / 256, y / 256)
        || solid(x / 256, (y + 223) / 256) || solid((x + 191) / 256, (y + 223) / 256);
}

void step(int left, int right, int jump) {
    vx = (right - left) * 24;
    if (jump && on_ground) vy = -110;
    vy += 6;
    if (vy > 120) vy = 120;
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
    if (!gem_taken && px > 1792 && px < 2560 && py < 2304) { gem_taken = 1; score += 100; }
    if (py > 4096) { px = 512; py = 2048; vy = 0; }
    frame++;
}

int get_x(void) { return px; }
int get_y(void) { return py; }
int get_score(void) { return score; }
int get_frame(void) { return frame; }
int get_gem(void) { return gem_taken; }
