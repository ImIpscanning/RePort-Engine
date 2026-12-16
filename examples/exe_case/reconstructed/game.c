/*
 * RECONSTRUCTION - NOT ORIGINAL SOURCE.
 * Rebuilt by RePort Engine from Ghidra 12.2 pseudocode (REA 7.1.0) of
 * examples/exe_case/build/platformer.exe (sha256 0c68837650d4071e6745a51bc553779a79adbdc274587d015af2474f0497cfaa),
 * plus .data initial values and COFF symbol names read from the EXE as data (never executed).
 * Evidence: ev_4eeb36b5512fbffe0c52a46efa60163454699294333a0b7dbc8714ccaf6ad816 (decompile_all, all functions)
 *           ev_ee5ed6b00ad2d808b6382ff059e1ec5e3bbdb15839a5d1c9004e63678e230bb7 (decompile_all, step only)
 * Licence: CC0 (our own binary). Behaviour verified against the EXE afterwards (tests/test_case_a.py); see RECONSTRUCTION.md.
 */

/* reconstructed from REA evidence ev_4eeb36b5..., Ghidra DAT_140005000 @0x140005000 (COFF symbol px, .data+0x00 = 0x200) */
int px = 512;
/* reconstructed from REA evidence ev_4eeb36b5..., Ghidra py @0x140005004 (.data+0x04 = 0x800) */
int py = 2048;
/* reconstructed from REA evidence ev_4eeb36b5..., Ghidra _vx @0x140005060 (.data+0x60 = 0) */
int vx = 0;
/* reconstructed from REA evidence ev_4eeb36b5..., Ghidra vy @0x140005064 (.data+0x64 = 0) */
int vy = 0;
/* reconstructed from REA evidence ev_4eeb36b5..., Ghidra on_ground @0x140005068 (.data+0x68 = 0) */
int on_ground = 0;
/* reconstructed from REA evidence ev_4eeb36b5..., Ghidra frame @0x14000506c (.data+0x6c = 0) */
int frame = 0;
/* reconstructed from REA evidence ev_4eeb36b5..., Ghidra score @0x140005070 (.data+0x70 = 0) */
int score = 0;
/* reconstructed from REA evidence ev_4eeb36b5..., Ghidra gem_taken @0x140005074 (.data+0x74 = 0) */
int gem_taken = 0;

/* reconstructed from REA evidence ev_ee5ed6b0..., Ghidra @0x1400014b0 (predicate inlined 4x per probe in step) */
int solid(int tx, int ty) {
    if (tx < 0 || tx >= 40) return 1;
    if (ty >= 12 && (tx < 20 || tx > 22)) return 1;
    if (ty == 9 && tx >= 6 && tx <= 10) return 1;
    return 0;
}

/* reconstructed from REA evidence ev_ee5ed6b0..., Ghidra @0x1400014b0 (box 192x224: offsets +0xbf, +0xdf) */
int collides(int x, int y) {
    int x0 = x / 256;
    int x1 = (x + 191) / 256;
    int y0 = y / 256;
    int y1 = (y + 223) / 256;
    if (solid(x0, y0) || solid(x1, y0) || solid(x0, y1) || solid(x1, y1)) return 1;
    return 0;
}

/* reconstructed from REA evidence ev_ee5ed6b0..., Ghidra @0x1400014b0 (sign idiom (char)((0<v)-(v<0))) */
int sign(int v) {
    if (v > 0) return 1;
    if (v < 0) return -1;
    return 0;
}

/* reconstructed from REA evidence ev_ee5ed6b0..., Ghidra step @0x1400014b0 */
void step(int l, int r, int j) {
    int s = 0;
    vx = (r - l) * 24;
    if (j != 0 && on_ground != 0) {
        vy = -110;
    }
    vy = vy + 6;
    if (vy > 120) {
        vy = 120;
    }
    if (!collides(px + vx, py)) {
        px = px + vx;
    } else {
        s = sign(vx);
        while (!collides(px + s, py)) {
            px = px + s;
        }
    }
    on_ground = 0;
    if (!collides(px, py + vy)) {
        py = py + vy;
    } else {
        s = sign(vy);
        while (!collides(px, py + s)) {
            py = py + s;
        }
        if (vy > 0) {
            on_ground = 1;
        }
        vy = 0;
    }
    if (py < 2304 && px >= 1793 && px < 2560 && gem_taken == 0) {
        gem_taken = 1;
        score = score + 100;
    }
    if (py > 4096) {
        px = 512;
        py = 2048;
        vy = 0;
    }
    frame++;
}

/* reconstructed from REA evidence ev_4eeb36b5..., Ghidra main @0x140001ad0 (printf arg 1: DAT_140005000) */
int get_x(void) { return px; }
/* reconstructed from REA evidence ev_4eeb36b5..., Ghidra main @0x140001ad0 (printf arg 2: py) */
int get_y(void) { return py; }
/* reconstructed from REA evidence ev_4eeb36b5..., Ghidra main @0x140001ad0 (printf arg 3: score) */
int get_score(void) { return score; }

/* ---- TEST-HARNESS ACCESSORS ------------------------------------------------------------------------------------
   Added after the reconstruction so the intermediate state can be compared with build/platformer_state.exe.
   They only read globals reconstructed above; they are not recovered from the binary and add no game logic. */
int get_vx(void) { return vx; }
int get_vy(void) { return vy; }
int get_ground(void) { return on_ground; }
int get_frame(void) { return frame; }
int get_gem(void) { return gem_taken; }
