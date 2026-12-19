// TS semantics fixture (CC0): output must be identical under node (TypeScript-transpiled) and the generated Luau.

interface Vec { x: number; y: number; label?: string }
enum Dir { Left = -1, None, Right }
enum Kind { Coin = "coin", Gem = "gem" }
const enum Flags { A = 1, B = 2, C = A | B }
type Shape = { kind: "circle"; r: number } | { kind: "rect"; w: number; h: number };

function addVec(a: Vec, b: Vec): Vec { return { x: a.x + b.x, y: a.y + b.y }; }
function area(s: Shape): number {
  switch (s.kind) {
    case "circle": return Math.round(Math.PI * s.r * s.r);
    case "rect": return s.w * s.h;
  }
}
function first<T>(xs: T[], fallback: T): T { return xs.length > 0 ? xs[0] : fallback; }
function describe(v: Vec): string { return `(${v.x}, ${v.y})` + (v.label ?? "") + (v.label ? "!" : ""); }

class Stack<T> {
  private items: T[] = [];
  push(v: T): this { this.items.push(v); return this; }
  pop(): T | undefined { return this.items.pop(); }
  size(): number { return this.items.length; }
}

abstract class Entity {
  static nextId = 1;
  readonly id: number;
  constructor(public x: number, public y: number) { this.id = Entity.nextId++; }
  abstract tick(): void;
  pos(): string { return `${this.id}@${this.x},${this.y}`; }
}
class Walker extends Entity {
  dir: Dir = Dir.Right;
  constructor(x: number, y: number, private speed: number) { super(x, y); }
  tick(): void {
    this.x += this.dir * this.speed;
    if (this.x > 10 || this.x < 0) this.dir = this.dir === Dir.Right ? Dir.Left : Dir.Right;
  }
}

const v = addVec({ x: 1, y: 2 }, { x: 3.5, y: -4, label: "b" });
console.log(describe(v), describe({ x: 0, y: 0, label: "o" }), area({ kind: "circle", r: 2 }), area({ kind: "rect", w: 3, h: 4 }));
console.log(Dir.Left, Dir.Right, Dir[Dir.None], Kind.Gem, Flags.C, first<number>([], 7), first(["a", "b"], "z"));
const st = new Stack<string>().push("a").push("b");
console.log(st.pop(), st.size(), st.pop(), st.pop(), st.size());
const ws: Entity[] = [new Walker(0, 0, 3), new Walker(9, 1, 2)];
for (let t = 0; t < 6; t++) for (const w of ws) w.tick();
console.log(ws.map((w) => w.pos()).join(" "), Entity.nextId);

const scores = new Map<string, number>();
for (const name of ["ann", "bob", "ann", "cy", "ann"]) scores.set(name, (scores.get(name) ?? 0) + 1);
const ranked = [...scores.entries()].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1));
console.log(ranked.map(([n, c]) => `${n}:${c}`).join(","), scores.size, scores.has("bob"));

let total = 0;
const nums: number[] = [3, 1, 4, 1, 5, 9, 2, 6];
for (const n of nums) { if (n % 2 === 0) continue; total += n; }
let maybe = undefined as Vec | undefined;
const xOr = maybe?.x ?? -1;
maybe = { x: 5, y: 6 };
console.log(total, xOr, maybe!.x, (maybe as Vec).y, nums.filter((n) => n > 3).length, (total / 3).toFixed(2), total | 0);

let h = 0;
for (const ch of "hash me") h = (Math.imul(h, 31) + ch.charCodeAt(0)) | 0;
console.log(h, h >>> 0, (h >>> 0).toString(16));
const tuple: [number, string] = [42, "x"];
const [num, str] = tuple;
console.log(num + 1, str + 1, `${tuple}`);
