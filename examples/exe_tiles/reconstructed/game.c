/*
 * RECONSTRUCTION - NOT ORIGINAL SOURCE
 *
 * Clean-room reconstruction of examples/exe_tiles/build/tiles.exe
 *   sha256 f591e89faeab6d5fde189516eab6174a59508164c2193d5d791a7024c2008abc
 *   (Windows x64 PE, stripped, CC0-1.0, own fixture of the RePort Engine project)
 * Evidence: REA ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96
 * Tools: REA 7.1.0 + Ghidra 12.2 (pseudocode), llvm-objdump (LLVM 23.1.8) for machine code
 *        and .rdata/.data bytes, Python 3.14.5 for byte-exact table extraction.
 * Licence: CC0-1.0 (same as the input).
 *
 * The binary has no symbols: EVERY name in this file (functions, globals, arrays,
 * locals) was assigned by the reconstructor. Ghidra labels are given per item.
 * Status: UNVERIFIED - validation against the EXE is done separately.
 * The stdin/stdout driver (FUN_140001d40) is deliberately not reconstructed here.
 */

/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96, Ghidra DAT_140003060 (.rdata+0x60, 8 x int32 LE); read only by FUN_140001d30 (palette accessor).
   Length 8 inferred from layout: next referenced object starts at 0x140003080. */
const int palette[8] = {
    0x6CA0DC, 0x2B1D0E, 0x8B5A2B, 0x3FA34D, 0xF2C230, 0xE04B3A, 0xFFFFFF, 0x101018
};

/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96, Ghidra DAT_140003080 (.rdata+0x80, 256 x int32 LE): 4 tiles of 8x8, row-major, values = palette indices */
const int tile_gfx[256] = {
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

/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96, Ghidra DAT_140003480 (.rdata+0x480, 64 x int32 LE): 8x8 player sprite, row-major, values = palette indices */
const int player_sprite[64] = {
    0, 0, 7, 7, 7, 7, 0, 0,
    0, 7, 5, 5, 5, 5, 7, 0,
    7, 5, 6, 5, 5, 6, 5, 7,
    7, 5, 5, 5, 5, 5, 5, 7,
    7, 5, 7, 7, 7, 7, 5, 7,
    0, 7, 5, 5, 5, 5, 7, 0,
    0, 7, 7, 0, 0, 7, 7, 0,
    7, 7, 0, 0, 0, 0, 7, 7
};

/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96, Ghidra DAT_140003580 (.rdata+0x580, 192 x int32 LE): 16 x 12 tile map, row-major.
   0 = empty, 1/2 = solid, 3 = coin (roles from FUN_140001360 / FUN_140001450 / FUN_140001ad0) */
const int level_map[192] = {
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

/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96, Ghidra DAT_140005000 (.data+0x0, int32, initial 0x80) - player x, 1/8 subpixel units (128 per tile) */
int g_x = 128;
/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96, Ghidra DAT_140005004 (.data+0x4, int32, initial 0x480) - player y */
int g_y = 1152;
/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96, Ghidra DAT_140005060 (.data+0x60, int32, initial 0) - x velocity */
int g_vx = 0;
/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96, Ghidra DAT_140005064 (.data+0x64, int32, initial 0) - y velocity */
int g_vy = 0;
/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96, Ghidra DAT_140005068 (.data+0x68, int32, initial 0) - on-ground flag */
int g_ground = 0;
/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96, Ghidra DAT_14000506c (.data+0x6c, int32, initial 0) - score */
int g_score = 0;
/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96, Ghidra DAT_140005070 (.data+0x70, int32, initial 0) - frame counter (not printed by the driver) */
int g_frame = 0;
/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96, Ghidra DAT_140005080 (.data+0x80, 192 x int32, zero: raw .data to +0x200 then .bss) - coin-taken flags per map cell */
int coin_taken[192];
/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96, Ghidra DAT_140005380 (.data+0x380, 12288 x int32, .bss zero) - 128 x 96 framebuffer of palette indices */
int framebuffer[12288];

/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96: no own address - factoring of the per-corner test inlined 4x in FUN_140001360 and
   FUN_1400014c0 (x range test first; rows outside 0..11 are not solid; tiles 1 and 2 are solid) */
int tile_blocks(int tx, int ty) {
    int t;
    if (tx < 0 || tx > 15) {
        return 1;
    }
    if (ty < 0 || ty > 11) {
        return 0;
    }
    t = level_map[ty * 16 + tx];
    return t == 1 || t == 2;
}

/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96, Ghidra FUN_140001360 - 128x128 box at (px,py) overlaps a blocking cell (corner order as in machine code) */
int collides(int px, int py) {
    return tile_blocks(px / 128, py / 128) || tile_blocks((px + 127) / 128, py / 128)
        || tile_blocks(px / 128, (py + 127) / 128) || tile_blocks((px + 127) / 128, (py + 127) / 128);
}

/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96, Ghidra: not recognised as a function; code at 0x140001450 (also inlined 4x in FUN_1400014c0) */
void collect_coin(int px, int py) {
    int i;
    if (px < -127 || px > 2047 || py < -127 || py > 1535) {
        return;
    }
    i = (py / 128) * 16 + px / 128;
    if (level_map[i] == 3 && coin_taken[i] == 0) {
        coin_taken[i] = 1;
        g_score += 10;
    }
}

/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96: no own address - the (v > 0) - (v < 0) setg/sets idiom inlined in FUN_1400014c0 */
int sign_of(int v) {
    if (v > 0) {
        return 1;
    }
    if (v < 0) {
        return -1;
    }
    return 0;
}

/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96, Ghidra FUN_1400014c0 - per-frame update, called by the driver with the three ints read from stdin (l, r, j) */
void game_step(int l, int r, int j) {
    int nx;
    int ny;
    int s;
    g_vx = (r - l) * 16;
    if (j != 0 && g_ground != 0) {
        g_vy = -56;
    }
    /* machine code: vy = min(vy, 61) + 3 (0x1400014ef..0x140001506) */
    g_vy = g_vy + 3;
    if (g_vy > 64) {
        g_vy = 64;
    }
    nx = g_x + g_vx;
    if (collides(nx, g_y) == 0) {
        g_x = nx;
    } else {
        s = sign_of(g_vx);
        while (collides(g_x + s, g_y) == 0) {
            g_x = g_x + s;
        }
    }
    g_ground = 0;
    ny = g_y + g_vy;
    if (collides(g_x, ny) == 0) {
        g_y = ny;
    } else {
        s = sign_of(g_vy);
        while (collides(g_x, g_y + s) == 0) {
            g_y = g_y + s;
        }
        if (g_vy > 0) {
            g_ground = 1;
        }
        g_vy = 0;
    }
    collect_coin(g_x, g_y);
    collect_coin(g_x + 127, g_y);
    collect_coin(g_x, g_y + 127);
    collect_coin(g_x + 127, g_y + 127);
    if (g_y > 1664) {
        g_x = 128;
        g_y = 1152;
        g_vy = 0;
        g_vx = 0;
    }
    g_frame++;
}

/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96, Ghidra FUN_140001ad0 - draws the 16x12 map (taken coins drawn as tile 0) then the sprite at (x/16, y/16) */
void render() {
    int ty;
    int tx;
    int t;
    int k;
    int i;
    int px;
    int py;
    int col;
    int row;
    for (ty = 0; ty < 12; ty++) {
        for (tx = 0; tx < 16; tx++) {
            t = level_map[ty * 16 + tx];
            if (t == 3) {
                if (coin_taken[ty * 16 + tx] == 0) {
                    t = 3;
                } else {
                    t = 0;
                }
            }
            for (k = 0; k < 64; k++) {
                framebuffer[(ty * 8 + k / 8) * 128 + tx * 8 + k % 8] = tile_gfx[t * 64 + k];
            }
        }
    }
    px = g_x / 16;
    py = g_y / 16;
    for (i = 0; i < 64; i++) {
        col = px + i % 8;
        row = py + i / 8;
        /* machine code tests bit i of immediate 0xC3667EFFFFFF7E3C; verified equal to (player_sprite[i] != 0) for all 64 i */
        if (col >= 0 && col < 128 && row >= 0 && row < 96 && player_sprite[i] != 0) {
            framebuffer[row * 128 + col] = player_sprite[i];
        }
    }
}

/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96, Ghidra FUN_140001c30 - renders, then hashes the framebuffer (driver inlines the same loop for column fbhash) */
int fb_hash() {
    int h;
    int i;
    render();
    h = 0;
    for (i = 0; i < 12288; i++) {
        h = (h * 31 + framebuffer[i] + 1) % 1000003;
    }
    return h;
}

/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96: code at 0x140001cb0 (not recognised by Ghidra) */
int get_x() {
    return g_x;
}

/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96: code at 0x140001cc0 (not recognised by Ghidra) */
int get_y() {
    return g_y;
}

/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96: code at 0x140001cd0 (not recognised by Ghidra) */
int get_vx() {
    return g_vx;
}

/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96: code at 0x140001ce0 (not recognised by Ghidra) */
int get_vy() {
    return g_vy;
}

/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96: code at 0x140001cf0 (not recognised by Ghidra) */
int get_ground() {
    return g_ground;
}

/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96: code at 0x140001d00 (not recognised by Ghidra) */
int get_score() {
    return g_score;
}

/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96: code at 0x140001d10 (not recognised by Ghidra) */
int get_frame() {
    return g_frame;
}

/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96: code at 0x140001d20 (not recognised by Ghidra); no bounds check in machine code */
int get_pixel(int i) {
    return framebuffer[i];
}

/* reconstructed from REA evidence ev_fa500b5f3dcd6d4315933c8a68ca5fb88a645507a741b7a0a09603f6aa2eac96: code at 0x140001d30 (not recognised by Ghidra); no bounds check in machine code */
int get_color(int i) {
    return palette[i];
}
