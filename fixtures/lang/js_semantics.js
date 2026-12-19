// JS semantics fixture (CC0): output must be identical under node and the generated Luau (tests/test_js.py).
// Untyped helper parameters force the dynamic helpers; typed locals exercise the checker-driven fast paths.

// numbers and their formatting
console.log(0.1 + 0.2, 1 / 3, 2 / 0, -2 / 0, 0 / 0, 1e21, 1e-7, 123e-20, 5e-324, 2 ** 53 + 2, -0, 100, 1.5e300 * 1e10);
console.log(String(0.000001), String(123456789.125), String(-1.5), (255).toString(16), (-255).toString(2));
console.log(7 % 3, -7 % 3, 7 % -3, 5.5 % 2, 2 ** 10, Math.floor(-3.5), Math.ceil(-3.5), Math.round(-2.5), Math.round(2.5));
console.log(Math.trunc(-4.7), Math.sign(-3), Math.max(1, 9, 4), Math.min(), Math.max(), Math.abs(-6), Math.hypot(3, 4));
console.log((1.005).toFixed(2), (12.3456).toFixed(1), (0).toFixed(3), Math.PI.toFixed(5));

// integer operators (ToInt32 / ToUint32)
console.log(7 | 0, -7.9 | 0, 2147483648 | 0, 4294967297 | 0, -1 >>> 0, -1 >>> 28, 1 << 31, 1 << 32, -16 >> 2);
console.log(5 & 3, 5 | 3, 5 ^ 3, ~0, ~-1, Math.imul(123456789, 987654321), Math.imul(-5, 7));
let seed = 12345;
for (let i = 0; i < 5; i++) seed = (seed * 1103515245 + 12345) >>> 0;
console.log("lcg", seed, (seed >>> 16) & 0x7fff);

// + with strings, truthiness, equality
function add(a, b) { return a + b; }
console.log(add(1, 2), add("1", 2), add(1, "2"), add("a", true), add(1, true), add([1, 2], 3), "x" + 1 + 2, 1 + 2 + "x");
function truthy(v) { return v ? "T" : "F"; }
console.log(truthy(0), truthy(""), truthy("0"), truthy(NaN), truthy(null), truthy([]), truthy({}), truthy(-1), truthy(" "));
function loose(a, b) { return a == b; }
console.log(loose(1, "1"), loose(0, ""), loose("1", true), loose(null, undefined), loose(null, 0), loose(NaN, NaN), 1 === 1.0);
console.log(0 || "d", "" || 0 || "z", 1 && "y", 0 && "n", null ?? "dflt", 0 ?? "dflt", "" ?? "dflt");
console.log(typeof 1, typeof "s", typeof true, typeof undefined, typeof {}, typeof [], typeof add);

// strings
const s = "Hello, World";
console.log(s.length, s.charAt(4), s[7], s.indexOf("o"), s.indexOf("o", 5), s.lastIndexOf("o"), s.indexOf("zz"));
console.log(s.slice(-5), s.slice(2, -3), s.substring(5, 2), s.toUpperCase(), s.toLowerCase(), s.includes("World"));
console.log("  pad ".trim() + "|", "7".padStart(3, "0"), "ab".padEnd(5, "xy"), "na".repeat(3), "a-b-c".split("-").length);
console.log("a,b,,c".split(","), "abc".split(""), s.startsWith("Hell"), s.endsWith("ld"), "x-y-x".replaceAll("x", "z"), s.charCodeAt(0));
console.log(parseInt("42px"), parseInt("-0x1F"), parseInt("101", 2), parseFloat("3.25e2xyz"), parseInt("zz"), Number(" 12 "), Number("1e3"), Number("abc"), Number(""));

// arrays
const xs = [5, 3, 8, 1];
xs.push(9, 2);
console.log(xs.length, xs.indexOf(8), xs.includes(4), xs.pop(), xs.shift(), xs.join("|"), xs);
const sorted = xs.slice().sort((a, b) => a - b);
console.log(sorted, xs, [10, 9, 1, 100].sort(), xs.map((x, i) => x * i), xs.filter((x) => x > 3));
console.log(xs.reduce((acc, x) => acc + x, 0), xs.reduce((acc, x) => acc * x), xs.some((x) => x > 7), xs.every((x) => x > 0));
console.log(xs.find((x) => x > 3), xs.findIndex((x) => x > 100), [1, 2, 3, 4, 5].splice(1, 2), [1, 2].concat([3, 4], 5), xs.at(-1));
/** @type {Array<[number, string]>} */
const pairs = [[2, "b"], [1, "a"], [2, "a"], [1, "b"]];
pairs.sort((p, q) => p[0] - q[0]);  // stable
console.log(pairs.map((p) => p.join("")).join(" "), [..."hey"].length, [...xs, 0, ...[7]], Array(3).fill(0));
const grid = [];
for (let y = 0; y < 3; y++) { const row = []; for (let x = 0; x < 3; x++) row.push(y * 3 + x); grid.push(row); }
console.log(grid[2][1], grid.map((r) => r.reduce((a, b) => a + b, 0)), Array.isArray(grid), Array.isArray("no"));
let k = 0;
const arr = [10, 20, 30];
console.log(arr[k++], arr[k++], k, arr[++k], arr.length);
arr[arr.length] = 40;
arr.length = 2;
console.log(arr);

// objects, destructuring, spread
// keys inserted in sorted order: for-in/Object.keys order is a documented difference otherwise
const o = { a: 2, b: 1, [`c${1}`]: 3 };
o.d = 4;
const { a, b: bee, zz = "def" } = o;
const [first, , third = "t", ...others] = [1, 2, undefined, 4, 5];
console.log(a, bee, zz, first, third, others, Object.keys(o), Object.values(o).length, "a" in o, "q" in o);
const merged = { ...o, a: 99 };
console.log(merged.a, merged.c1, JSONish(merged));
function JSONish(obj) { return Object.entries(obj).map(([key, v]) => key + "=" + v).join("&"); }
let p = 1, q = 2;
[p, q] = [q, p];
console.log(p, q);

// classes, statics, inheritance, closures
class Shape {
  static count = 0;
  sides = 0;
  constructor(name) { this.name = name; Shape.count++; }
  describe() { return `${this.name} with ${this.sides} sides`; }
  static total() { return "shapes:" + this.count; }
  toString() { return "Shape(" + this.name + ")"; }
}
class Square extends Shape {
  sides = 4;
  constructor(size) { super("square"); this.size = size; }
  area() { return this.size * this.size; }
  describe() { return super.describe() + ", area " + this.area(); }
}
const sq = new Square(3);
console.log(sq.describe(), new Shape("blob").describe(), Shape.total(), Square.total(), sq instanceof Shape, `${sq}`);
function counter() { let n = 0; return { inc: () => ++n, get: () => n }; }
const c1 = counter(), c2 = counter();
c1.inc(); c1.inc(); c2.inc();
console.log(c1.get(), c2.get());
const adders = [];
for (let i = 0; i < 3; i++) { const j = i; adders.push((x) => x + j); }
console.log(adders.map((f) => f(10)));

// an event emitter written in the subset
class Emitter {
  constructor() { this.handlers = new Map(); }
  on(evt, fn) { if (!this.handlers.has(evt)) this.handlers.set(evt, []); this.handlers.get(evt).push(fn); return this; }
  emit(evt, ...args) { const hs = this.handlers.get(evt); if (!hs) return 0; for (const h of hs) h(...args); return hs.length; }
}
const em = new Emitter();
const log = [];
em.on("hit", (d) => log.push("a" + d)).on("hit", (d) => log.push("b" + d * 2));
console.log(em.emit("hit", 5), em.emit("miss"), log);

// control flow
function grade(n) {
  switch (n) {
    case 1: case 2: return "low";
    case 3: { const t = "mid"; return t; }
    default: return "high";
  }
}
let w = 0, d = 0;
do { d += 2; } while (d < 7);
w = d;
const seen = new Set([1, 2, 2, 3]);
seen.add(4); seen.delete(1);
console.log(grade(1), grade(3), grade(9), w, seen.size, seen.has(2), [...seen]);
let msg = "none";
try { throw new Error("boom"); } catch (e) { msg = e.message + "/" + (e instanceof Error); } finally { msg += "!"; }
console.log(msg, String(new Error("x")));
const maybe = { inner: { v: 7 } };
const nothing = null;
console.log(maybe?.inner.v, nothing?.inner, maybe.missing ?? "fallback");
for (const key in { x: 1, y: 2 }) console.log("key", key);
let acc = "";
for (let i = 0; i < 10; i++) { if (i % 2) continue; if (i > 6) break; acc += i; }
console.log(acc);
