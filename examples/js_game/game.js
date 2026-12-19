// Comet Courier: a small original side-view game written for RePort Engine's JavaScript frontend (CC0).
// Deterministic: fixed step, integer sub-pixel units (16 per px), no Math.random (own 32-bit xorshift PRNG).
// Host contract: step(left, right, jump) once per frame; get_* accessors for the state.

const TILE = 16 * 8;  // 8 px tiles, 16 units per px
const W = 20, H = 12;
const LEVEL = [
  "....................",
  "....................",
  ".....s........s.....",
  "...######...#####...",
  "....................",
  ".s..............s...",
  "######...d...#######",
  "....................",
  "........s...........",
  "..##############....",
  "....................",
  "###############..###",
];
const GRAVITY = 6, JUMP = -112, SPEED = 22, MAX_FALL = 120;
const State = { TITLE: 0, PLAY: 1, DEAD: 2, OVER: 3 };

function solid(tx, ty) {
  if (tx < 0 || tx >= W) return true;
  if (ty < 0 || ty >= H) return false;
  return LEVEL[ty][tx] === "#";
}

function find(ch) {
  const out = [];
  LEVEL.forEach((row, y) => {
    for (let x = 0; x < row.length; x++) if (row[x] === ch) out.push({ x, y });
  });
  return out;
}

class Emitter {
  constructor() { this.handlers = new Map(); }
  on(evt, fn) {
    if (!this.handlers.has(evt)) this.handlers.set(evt, []);
    this.handlers.get(evt).push(fn);
  }
  emit(evt, value) {
    const hs = this.handlers.get(evt);
    if (hs) for (const h of hs) h(value);
  }
}

class Body {
  constructor(x, y, w, h) {
    this.x = x; this.y = y; this.w = w; this.h = h;
    this.vx = 0; this.vy = 0;
  }
  overlaps(o) {
    return this.x < o.x + o.w && o.x < this.x + this.w && this.y < o.y + o.h && o.y < this.y + this.h;
  }
}

class Drone extends Body {
  constructor(x, y, range) {
    super(x, y, TILE, TILE);
    this.left = x - range;
    this.right = x + range;
    this.vx = 9;
  }
  update() {
    this.x += this.vx;
    if (this.x < this.left || this.x > this.right) {
      this.vx = -this.vx;
      this.x += this.vx;
    }
  }
}

class World {
  constructor() {
    this.events = new Emitter();
    this.state = State.TITLE;
    this.timer = 0;
    this.frame = 0;
    this.best = 0;
    this.seed = 2463534242;
    this.stats = { jumps: 0, stars: 0, hits: 0 };
    this.events.on("star", (bonus) => { this.score += 10 + bonus; this.stats.stars++; });
    this.events.on("hit", () => { this.lives--; this.stats.hits++; this.respawn(); });
    this.reset();
  }
  reset() {
    this.player = new Body(TILE, 4 * TILE, 12 * 16, 14 * 16);
    this.stars = find("s").map((c) => new Body(c.x * TILE + 32, c.y * TILE + 32, 64, 64));
    this.drones = find("d").map((c) => new Drone(c.x * TILE, c.y * TILE, 3 * TILE));
    this.score = 0;
    this.lives = 3;
    this.ground = false;
  }
  rand() {
    // xorshift32 on uint32 values: exercises <<, >>> and ^ with JS ToInt32/ToUint32 semantics
    let s = this.seed;
    s ^= s << 13; s >>>= 0;
    s ^= s >>> 17;
    s ^= s << 5; s >>>= 0;
    this.seed = s;
    return s;
  }
  moveX(b) {
    b.x += b.vx;
    if (b.vx === 0) return;
    const edge = b.vx > 0 ? b.x + b.w - 1 : b.x;
    const tx = Math.floor(edge / TILE);
    for (let ty = Math.floor(b.y / TILE); ty <= Math.floor((b.y + b.h - 1) / TILE); ty++) {
      if (solid(tx, ty)) {
        b.x = b.vx > 0 ? tx * TILE - b.w : (tx + 1) * TILE;
        b.vx = 0;
        return;
      }
    }
  }
  moveY(b) {
    b.y += b.vy;
    this.ground = false;
    const edge = b.vy > 0 ? b.y + b.h - 1 : b.y;
    const ty = Math.floor(edge / TILE);
    for (let tx = Math.floor(b.x / TILE); tx <= Math.floor((b.x + b.w - 1) / TILE); tx++) {
      if (!solid(tx, ty)) continue;
      if (b.vy > 0) { b.y = ty * TILE - b.h; this.ground = true; } else b.y = (ty + 1) * TILE;
      b.vy = 0;
      return;
    }
  }
  respawn() {
    const p = this.player;
    p.x = TILE; p.y = 4 * TILE; p.vx = 0; p.vy = 0;
  }
  step(left, right, jump) {
    this.frame++;
    switch (this.state) {
      case State.TITLE:
        if (jump) { this.reset(); this.state = State.PLAY; }
        break;
      case State.PLAY:
        this.play(left, right, jump);
        break;
      case State.DEAD:
        if (--this.timer <= 0) this.state = this.lives > 0 ? State.PLAY : State.OVER;
        break;
      default:
        if (++this.timer > 90) { this.state = State.TITLE; this.timer = 0; }
    }
  }
  play(left, right, jump) {
    const p = this.player;
    p.vx = (right ? SPEED : 0) - (left ? SPEED : 0);
    if (jump && this.ground) { p.vy = JUMP; this.stats.jumps++; }
    p.vy = Math.min(p.vy + GRAVITY, MAX_FALL);
    this.moveX(p);
    this.moveY(p);
    for (let i = 0; i < this.drones.length; i++) {
      const d = this.drones[i];
      d.update();
      if (!d.overlaps(p)) continue;
      if (p.vy > 0 && p.y + p.h - d.y < 48) {
        this.drones.splice(i, 1);
        this.score += 50;
        p.vy = JUMP / 2 | 0;
      } else {
        this.events.emit("hit");
        this.die();
      }
      break;
    }
    const taken = this.stars.filter((s) => s.overlaps(p));
    for (const s of taken) {
      this.stars.splice(this.stars.indexOf(s), 1);
      this.events.emit("star", this.rand() % 7);
    }
    if (p.y > H * TILE) { this.events.emit("hit"); this.die(); }
    if (this.stars.length === 0) { this.score += 100 * this.lives; this.stars = find("s").map((c) => new Body(c.x * TILE + 32, c.y * TILE + 32, 64, 64)); }
    this.best = Math.max(this.best, this.score);
  }
  die() {
    this.state = State.DEAD;
    this.timer = this.lives > 0 ? 30 : 1;
  }
  hud() {
    const label = ["TITLE", "PLAY", "OUCH", "GAME OVER"][this.state];
    return `${label} SCORE ${String(this.score).padStart(5, "0")} BEST ${this.best} LIVES ${this.lives} STARS ${this.stars.length}`;
  }
}

const world = new World();

export function step(left, right, jump) { world.step(left, right, jump); }
export function get_x() { return world.player.x; }
export function get_y() { return world.player.y; }
export function get_vy() { return world.player.vy; }
export function get_score() { return world.score; }
export function get_best() { return world.best; }
export function get_lives() { return world.lives; }
export function get_state() { return world.state; }
export function get_frame() { return world.frame; }
export function get_stars() { return world.stars.length; }
export function get_drones() { return world.drones.length; }
export function get_ground() { return world.ground ? 1 : 0; }
export function get_jumps() { return world.stats.jumps; }
export function get_seed() { return world.seed; }
export function get_hud() { return world.hud(); }
export function get_hud_len() { return world.hud().length; }
export function solid_at(tx, ty) { return solid(tx, ty) ? 1 : 0; }
export function star_x(i) { return world.stars[i].x; }
export function star_y(i) { return world.stars[i].y; }
export function drone_x(i) { return world.drones[i].x; }
export function drone_y(i) { return world.drones[i].y; }
