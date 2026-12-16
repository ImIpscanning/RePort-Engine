/* RePort Engine 2.5D test: original lane side-scroller core (CC0, written for this project).
   Fixed-point: 256 units = 1 tile. Three depth lanes (0 front .. 2 back). One step() = one 60 Hz frame. */
int px = 512;
int py = 2816;
int vy = 0;
int lane = 1;
int cooldown = 0;
int on_ground = 0;
int score = 0;
int star = 0;
int frame = 0;

int solid(int tx, int ty, int ln) {
    if (tx < 0 || tx >= 48) return 1;
    if (ty >= 12 && !(ln == 1 && tx >= 14 && tx <= 16)) return 1;
    if (ln == 0 && tx == 10 && ty >= 9) return 1;
    if (ln == 2 && ty == 9 && tx >= 6 && tx <= 9) return 1;
    return 0;
}

int hit(int x, int y, int ln) {
    return solid(x / 256, y / 256, ln) || solid((x + 191) / 256, y / 256, ln)
        || solid(x / 256, (y + 223) / 256, ln) || solid((x + 191) / 256, (y + 223) / 256, ln);
}

void step(int h, int lane_move, int jump) {
    if (cooldown > 0) cooldown--;
    if (lane_move != 0 && cooldown == 0) {
        int target = lane + lane_move;
        if (target >= 0 && target <= 2 && !hit(px, py, target)) { lane = target; cooldown = 12; }
    }
    int vx = h * 20;
    if (jump && on_ground) vy = -100;
    vy += 6;
    if (vy > 120) vy = 120;
    int dx = (vx > 0) - (vx < 0);
    if (!hit(px + vx, py, lane)) px += vx;
    else { while (!hit(px + dx, py, lane)) px += dx; }
    int dy = (vy > 0) - (vy < 0);
    on_ground = 0;
    if (!hit(px, py + vy, lane)) py += vy;
    else {
        while (!hit(px, py + dy, lane)) py += dy;
        if (vy > 0) on_ground = 1;
        vy = 0;
    }
    if (!star && lane == 2 && px > 1536 && px < 2560 && py < 2304) { star = 1; score += 50; }
    if (py > 4096) { px = 512; py = 2816; vy = 0; lane = 1; }
    frame++;
}

int get_x(void) { return px; }
int get_y(void) { return py; }
int get_lane(void) { return lane; }
int get_score(void) { return score; }
int get_frame(void) { return frame; }
