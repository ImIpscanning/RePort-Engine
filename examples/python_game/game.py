"""Coin Runner: a small original side-view game written for RePort Engine's Python frontend (CC0).

Deterministic: fixed-step, integer sub-pixel units (16 per pixel), no randomness besides an own LCG.
Host contract: step(left, right, jump) once per frame; get_* accessors for the state."""
import math

TILE = 16 * 8          # 8 px tiles, 16 units per px
W, H = 20, 12
LEVEL = [
    "....................",
    "....................",
    "......c.......c.....",
    "....#####...#####...",
    "....................",
    "..c.............c...",
    "#####....e...#######",
    "....................",
    ".........c..........",
    "...#############....",
    "....................",
    "################..##",
]
GRAVITY = 6
JUMP = -110
SPEED = 24
MAX_FALL = 120


class Body:
    def __init__(self, x, y, w, h):
        self.x = x
        self.y = y
        self.w = w
        self.h = h
        self.vx = 0
        self.vy = 0

    def overlaps(self, other):
        return self.x < other.x + other.w and other.x < self.x + self.w and \
            self.y < other.y + other.h and other.y < self.y + self.h


class Enemy(Body):
    def __init__(self, x, y, left, right):
        Body.__init__(self, x, y, TILE, TILE)
        self.left = left
        self.right = right
        self.vx = 8

    def update(self):
        self.x += self.vx
        if self.x < self.left or self.x > self.right:
            self.vx = -self.vx
            self.x += self.vx


def solid(tx, ty):
    if tx < 0 or tx >= W:
        return True
    if ty < 0 or ty >= H:
        return False
    return LEVEL[ty][tx] == "#"


def _find(ch):
    out = []
    for y, row in enumerate(LEVEL):
        for x in range(len(row)):
            if row[x] == ch:
                out.append([x, y])
    return out


class World:
    def __init__(self):
        self.player = Body(TILE, 4 * TILE, 12 * 16, 14 * 16)
        self.coins = [Body(c[0] * TILE + 32, c[1] * TILE + 32, 64, 64) for c in _find("c")]
        self.enemies = [Enemy(e[0] * TILE, e[1] * TILE, e[0] * TILE - 3 * TILE, e[0] * TILE + 3 * TILE) for e in _find("e")]
        self.score = 0
        self.lives = 3
        self.frame = 0
        self.ground = False
        self.seed = 4242
        self.stats = {"jumps": 0, "coins": 0, "hits": 0}

    def rand(self):
        # products stay below 2^53, so the Luau port (doubles) is exact
        self.seed = (self.seed * 75 + 74) % 65537
        return self.seed // 16

    def move_x(self, b):
        b.x += b.vx
        if b.vx == 0:
            return
        edge = b.x + b.w - 1 if b.vx > 0 else b.x
        tx = edge // TILE
        for ty in range(b.y // TILE, (b.y + b.h - 1) // TILE + 1):
            if solid(tx, ty):
                b.x = tx * TILE - b.w if b.vx > 0 else (tx + 1) * TILE
                b.vx = 0
                return

    def move_y(self, b):
        b.y += b.vy
        self.ground = False
        edge = b.y + b.h - 1 if b.vy > 0 else b.y
        ty = edge // TILE
        for tx in range(b.x // TILE, (b.x + b.w - 1) // TILE + 1):
            if solid(tx, ty):
                if b.vy > 0:
                    b.y = ty * TILE - b.h
                    self.ground = True
                else:
                    b.y = (ty + 1) * TILE
                b.vy = 0
                return

    def respawn(self):
        self.player.x = TILE
        self.player.y = 4 * TILE
        self.player.vx = 0
        self.player.vy = 0

    def step(self, left, right, jump):
        p = self.player
        p.vx = (SPEED if right else 0) - (SPEED if left else 0)
        if jump and self.ground:
            p.vy = JUMP
            self.stats["jumps"] += 1
        p.vy = min(p.vy + GRAVITY, MAX_FALL)
        self.move_x(p)
        self.move_y(p)
        for e in self.enemies:
            e.update()
            if e.overlaps(p):
                if p.vy > 0 and p.y + p.h - e.y < 48:
                    self.enemies.remove(e)
                    self.score += 50
                    p.vy = JUMP // 2
                else:
                    self.lives -= 1
                    self.stats["hits"] += 1
                    self.respawn()
                break
        taken = [c for c in self.coins if c.overlaps(p)]
        for c in taken:
            self.coins.remove(c)
            self.score += 10 + self.rand() % 5
            self.stats["coins"] += 1
        if p.y > H * TILE:
            self.lives -= 1
            self.respawn()
        if self.lives <= 0:
            self.__init__()
        self.frame += 1

    def hud(self):
        return f"SCORE {self.score:5d}  LIVES {self.lives}  COINS {len(self.coins)}"


world = World()


def step(left, right, jump):
    world.step(left, right, jump)


def get_x(): return world.player.x
def get_y(): return world.player.y
def get_vy(): return world.player.vy
def get_score(): return world.score
def get_lives(): return world.lives
def get_frame(): return world.frame
def get_coins(): return len(world.coins)
def get_enemies(): return len(world.enemies)
def get_ground(): return 1 if world.ground else 0
def get_jumps(): return world.stats["jumps"]
def get_dist(): return math.floor(math.sqrt(world.player.x * world.player.x + world.player.y * world.player.y))
def get_hud(): return world.hud()
def get_hud_len(): return len(world.hud())
def solid_at(tx, ty): return 1 if solid(tx, ty) else 0
def coin_x(i): return world.coins[i].x
def coin_y(i): return world.coins[i].y
def enemy_x(i): return world.enemies[i].x
def enemy_y(i): return world.enemies[i].y
