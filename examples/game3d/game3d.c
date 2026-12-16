/* RePort Engine Test B: original small 3D game core (CC0, written for this project).
   Units: millimetres (int), Y up, one step() = one 60 Hz frame. Player box: 600 x 1800 x 600, origin at the feet. */
int px = 0;
int py = 0;
int pz = 0;
int vx = 0;
int vy = 0;
int vz = 0;
int grounded = 0;
int coins = 0;
int c0 = 0;
int c1 = 0;
int c2 = 0;
int frame = 0;

/* static boxes: 0 floor, 1 low step, 2 high step, 3 wall. k: 0 minx 1 miny 2 minz 3 maxx 4 maxy 5 maxz */
int box(int i, int k) {
    if (i == 0) { if (k == 0) return -20000; if (k == 1) return -1000; if (k == 2) return -20000; if (k == 3) return 20000; if (k == 4) return 0; return 20000; }
    if (i == 1) { if (k == 0) return 2000; if (k == 1) return 0; if (k == 2) return -1000; if (k == 3) return 4000; if (k == 4) return 1000; return 1000; }
    if (i == 2) { if (k == 0) return 5000; if (k == 1) return 0; if (k == 2) return -1000; if (k == 3) return 7000; if (k == 4) return 2000; return 1000; }
    if (k == 0) return -1000; if (k == 1) return 0; if (k == 2) return 6000; if (k == 3) return 1000; if (k == 4) return 3000; return 7000;
}

int overlap(int x, int y, int z) {
    for (int i = 0; i < 4; i++) {
        if (x - 300 < box(i, 3) && box(i, 0) < x + 300 && y < box(i, 4) && box(i, 1) < y + 1800
            && z - 300 < box(i, 5) && box(i, 2) < z + 300) return 1;
    }
    return 0;
}

int sign(int v) { return (v > 0) - (v < 0); }

void step(int ix, int iz, int jump) {
    vx = ix * 120;
    vz = iz * 120;
    if (jump && grounded) vy = 330;
    vy -= 15;
    if (vy < -400) vy = -400;
    int d = sign(vx);
    if (!overlap(px + vx, py, pz)) px += vx;
    else { while (!overlap(px + d, py, pz)) px += d; }
    d = sign(vz);
    if (!overlap(px, py, pz + vz)) pz += vz;
    else { while (!overlap(px, py, pz + d)) pz += d; }
    d = sign(vy);
    grounded = 0;
    if (!overlap(px, py + vy, pz)) py += vy;
    else {
        while (!overlap(px, py + d, pz)) py += d;
        if (vy < 0) grounded = 1;
        vy = 0;
    }
    if (!c0 && px > 2500 && px < 3500 && py >= 1000 && py < 2000) { c0 = 1; coins++; }
    if (!c1 && px > 5500 && px < 6500 && py >= 2000 && py < 3000) { c1 = 1; coins++; }
    if (!c2 && pz > 3500 && pz < 4500 && py < 1000) { c2 = 1; coins++; }
    if (py < -10000) { px = 0; py = 0; pz = 0; vy = 0; }
    frame++;
}

int get_x(void) { return px; }
int get_y(void) { return py; }
int get_z(void) { return pz; }
int get_coins(void) { return coins; }
int get_frame(void) { return frame; }
int get_grounded(void) { return grounded; }
