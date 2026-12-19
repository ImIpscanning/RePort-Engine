// Lantern Maze: a small original top-down game written for RePort Engine's TypeScript frontend (CC0).
// Deterministic: fixed step, integer units (128 per tile), own LCG. Host contract: step(left, right, jump) once per
// frame (left/right turn on press, jump walks forward while held); get_* accessors for the state.

enum Dir { North, East, South, West }
enum Phase { Title = "title", Play = "play", Caught = "caught", Won = "won" }

interface Point { x: number; y: number }
interface Actor extends Point { dir: Dir; speed: number; moving?: boolean }
type Pickup = { kind: "gem"; at: Point; value: number } | { kind: "oil"; at: Point; fuel: number };

const TILE = 128;
const MAZE: string[] = [
  "####################",
  "#g.....#....o.....g#",
  "#.###..#..####.##..#",
  "#...#.....#......#.#",
  "###.#.###.#.####.#.#",
  "#...#...#...#..g.#.#",
  "#.#####.#####.##.#.#",
  "#.o...#.....#....#.#",
  "#.###.#.###.#.####.#",
  "#g..#...#.....h..o.#",
  "#...#.g.#.##.......#",
  "####################",
];
const W = MAZE[0].length, H = MAZE.length;
const DX: readonly number[] = [0, 1, 0, -1];
const DY: readonly number[] = [-1, 0, 1, 0];

function wall(tx: number, ty: number): boolean {
  if (tx < 0 || ty < 0 || tx >= W || ty >= H) return true;
  return MAZE[ty].charAt(tx) === "#";
}

class Pool<T extends { alive: boolean }> {
  private items: T[] = [];
  add(item: T): T { this.items.push(item); return item; }
  live(): T[] { return this.items.filter((i) => i.alive); }
  count(): number { return this.live().length; }
  each(fn: (item: T, index: number) => void): void { this.live().forEach(fn); }
}

class Ghost implements Actor {
  alive = true;
  moving = true;
  constructor(public x: number, public y: number, public dir: Dir, public speed: number) {}
}

class Game {
  phase: Phase = Phase.Title;
  player: Actor = { x: 0, y: 0, dir: Dir.East, speed: 16 };
  ghosts = new Pool<Ghost>();
  pickups: Pickup[] = [];
  fuel = 0;
  score = 0;
  frame = 0;
  timer = 0;
  seed = 7;
  turns = 0;
  private prevL = 0;
  private prevR = 0;
  log: Map<string, number> = new Map();

  start(): void {
    this.phase = Phase.Play;
    this.player = { x: TILE, y: TILE, dir: Dir.East, speed: 16 };
    this.ghosts = new Pool<Ghost>();
    this.pickups = [];
    this.fuel = 600;
    this.score = 0;
    this.timer = 0;
    MAZE.forEach((row, ty) => {
      for (let tx = 0; tx < W; tx++) {
        const c = row.charAt(tx), at: Point = { x: tx * TILE, y: ty * TILE };
        if (c === "g") this.pickups.push({ kind: "gem", at, value: 25 + (tx * 7 + ty * 3) % 10 });
        else if (c === "o") this.pickups.push({ kind: "oil", at, fuel: 240 });
        else if (c === "h") this.ghosts.add(new Ghost(at.x, at.y, Dir.West, 8));
      }
    });
    this.ghosts.add(new Ghost(9 * TILE, 3 * TILE, Dir.North, 8));
  }

  rand(n: number): number {
    this.seed = (this.seed * 1103515245 + 12345) % 2147483648;  // products stay below 2^53: exact in doubles
    return Math.floor(this.seed / 65536) % n;
  }

  tryMove(a: Actor): boolean {
    // only change tiles when aligned; between tiles keep sliding
    const nx = a.x + DX[a.dir] * a.speed, ny = a.y + DY[a.dir] * a.speed;
    const tx = Math.floor((a.dir === Dir.East ? nx + TILE - 1 : nx) / TILE);
    const ty = Math.floor((a.dir === Dir.South ? ny + TILE - 1 : ny) / TILE);
    if (wall(tx, ty)) return false;
    a.x = nx; a.y = ny;
    return true;
  }

  step(left: number, right: number, jump: number): void {
    this.frame++;
    if (this.phase === Phase.Title) { if (jump) this.start(); }
    else if (this.phase === Phase.Play) this.play(left, right, jump);
    else if (++this.timer > 60) { this.phase = Phase.Title; this.timer = 0; }
    this.prevL = left; this.prevR = right;
  }

  play(left: number, right: number, jump: number): void {
    const p = this.player;
    const aligned = p.x % TILE === 0 && p.y % TILE === 0;
    if (aligned && left && !this.prevL) { p.dir = (p.dir + 3) % 4; this.turns++; }
    if (aligned && right && !this.prevR) { p.dir = (p.dir + 1) % 4; this.turns++; }
    p.moving = (jump !== 0 || !aligned) && this.tryMove(p);
    this.fuel -= p.moving ? 2 : 1;
    this.ghosts.each((g) => {
      if (g.x % TILE === 0 && g.y % TILE === 0) {
        const gx = g.x / TILE, gy = g.y / TILE;
        if (wall(gx + DX[g.dir], gy + DY[g.dir]) || this.rand(4) === 0) {
          const options = [Dir.North, Dir.East, Dir.South, Dir.West].filter((d) => !wall(gx + DX[d], gy + DY[d]));
          g.dir = options.length > 0 ? options[this.rand(options.length)] : g.dir;
        }
      }
      this.tryMove(g);
      if (Math.abs(g.x - p.x) < TILE / 2 && Math.abs(g.y - p.y) < TILE / 2) this.end(Phase.Caught, "ghost");
    });
    this.pickups = this.pickups.filter((it) => {
      if (Math.abs(it.at.x - p.x) >= TILE / 2 || Math.abs(it.at.y - p.y) >= TILE / 2) return true;
      if (it.kind === "gem") this.score += it.value;
      else this.fuel = Math.min(this.fuel + it.fuel, 900);
      this.count(it.kind);
      return false;
    });
    if (this.fuel <= 0) this.end(Phase.Caught, "dark");
    else if (!this.pickups.some((it) => it.kind === "gem")) { this.score += this.fuel >> 2; this.end(Phase.Won, "won"); }
  }

  count(key: string): void { this.log.set(key, (this.log.get(key) ?? 0) + 1); }

  end(phase: Phase, why: string): void {
    if (this.phase !== Phase.Play) return;
    this.phase = phase;
    this.timer = 0;
    this.count(why);
  }

  hud(): string {
    const gems = this.pickups.filter((it) => it.kind === "gem").length;
    return `${this.phase.toUpperCase()} ${this.score.toString().padStart(4, " ")} FUEL ${Math.max(0, this.fuel)} GEMS ${gems}`;
  }
}

const game = new Game();
const PHASES: Phase[] = [Phase.Title, Phase.Play, Phase.Caught, Phase.Won];

export function step(left: number, right: number, jump: number): void { game.step(left, right, jump); }
export function get_x(): number { return game.player.x; }
export function get_y(): number { return game.player.y; }
export function get_dir(): number { return game.player.dir; }
export function get_phase(): number { return PHASES.indexOf(game.phase); }
export function get_score(): number { return game.score; }
export function get_fuel(): number { return game.fuel; }
export function get_frame(): number { return game.frame; }
export function get_turns(): number { return game.turns; }
export function get_items(): number { return game.pickups.length; }
export function get_ghosts(): number { return game.ghosts.count(); }
export function get_ghost_sum(): number { let s = 0; game.ghosts.each((g) => { s += g.x * 3 + g.y; }); return s; }
export function get_seed(): number { return game.seed; }
export function get_events(): number { let n = 0; for (const [k, v] of game.log) n += v * (k.length + 1); return n; }
export function get_hud(): string { return game.hud(); }
export function get_hud_len(): number { return game.hud().length; }
export function solid_at(tx: number, ty: number): number { return wall(tx, ty) ? 1 : 0; }
export function item_x(i: number): number { return game.pickups[i].at.x; }
export function item_y(i: number): number { return game.pickups[i].at.y; }
export function ghost_x(i: number): number { return game.ghosts.live()[i].x; }
export function ghost_y(i: number): number { return game.ghosts.live()[i].y; }
