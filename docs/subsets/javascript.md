# JavaScript subset (report/jsfront.py) — transformed (V5 §10)

Status: frontend implemented and tested; the example (examples/js_game) is demonstrated against node on 9 suites /
34,244 frames (evidence/latest.json). Not yet run inside Roblox Studio (no studio-playtest.json for this case).

## Pipeline
`report/js_ast.js` runs under the pinned node (tools/node, 24.24.0) and uses the official TypeScript compiler API
(tools/typescript, 5.9.3) to parse the file and type-check it with `allowJs` + `checkJs` against the ES2022 library
plus a one-line `console` declaration (no DOM, no Node typings). It prints a JSON syntax tree annotated with the
checker's type category per expression; it never executes the source. `report/jsfront.py` lowers that tree to UIR v3
dialect `dyn-1` (validated by `uir.validate`) and `report/luau_dyn.py` emits Luau. JS runtime semantics live in named
helpers (`js_base`, `js_bits`, `js_math`, `js_num`, `js_class`, `js_coll`) registered into `luau_dyn.HELPERS` by
jsfront; only the helpers a module uses are emitted, so the generated ModuleScript needs nothing else at run time.

Static types: when the checker reports no type errors (lint-only codes such as "always truthy" are ignored), its
types select native Luau for `+`, conditions, `&&`/`||`, `==`, indexing and method calls. With any type error, the
file is lowered with the dynamic helpers everywhere (an info diagnostic says so). Both paths are tested against node
on the same fixture. Caveat: a value whose run-time type contradicts its static type (reachable only through `any`,
untyped parameters or JSDoc casts) is outside the subset.

## Calling convention
Every JS function becomes a Luau function whose first parameter is `this`. `f(x)` -> `f(nil, x)`; `o.m(x)` ->
`o:m(x)`; arrow functions take a dummy first parameter and see the enclosing `this` lexically (a captured local).
Array callbacks are called with `nil` as `this`. Exported functions are wrapped, so the host calls
`Game.step(l, r, j)`; exported classes/objects keep the convention (`Game.Cls.new(...)`, `obj.m(obj, ...)`).

## Supported
- `let`/`const` (block scoped: a `local` per block, declared at block start so hoisted functions see later names),
  `var` (hoisted to the function), function declarations (hoisted), closures, arrow functions, default and rest
  parameters, one-level and nested destructuring (array/object, defaults, array rest) in declarations, parameters
  and `for-of`; `[a, b] = [b, a]`.
- numbers (doubles in both languages), strings (ASCII-exact), booleans, `null`/`undefined`, arrays, object
  literals (incl. computed keys, shorthand, methods, spread), template literals, `Map`, `Set`.
- classes: constructors, methods, static methods and fields, instance fields, `extends`/`super(...)`/`super.m()`,
  `instanceof`, `toString()` used by string conversion.
- modules: one self-contained file; `export function/const/let/class` and `export { a, b as c }`.
- `if`, `while`, `do-while`, C-style `for` (with `continue` running the incrementor), `for-of` (arrays, strings,
  Map, Set), `for-in` (order caveat below), `switch` (strict equality, grouped labels, `break`/`return`-terminated
  cases), `break`/`continue`, `try/catch/finally`, `throw`, `new Error(msg)`.
- `Math` (floor ceil abs sqrt sin cos tan atan atan2 asin acos exp log log2 log10 pow round trunc sign min max imul
  hypot, constants), `Number(...)`, `String(...)`, `Boolean(...)`, `parseInt`, `parseFloat`, `isNaN`, `isFinite`,
  `Number.isInteger/isFinite/isNaN/parseInt/parseFloat` and constants, `Object.keys/values/entries/assign/freeze`,
  `Array.isArray`, `Array.from`, `Array(n).fill(v)`, `console.log`.
- string methods: charAt charCodeAt at indexOf lastIndexOf includes startsWith endsWith slice substring
  toUpperCase toLowerCase trim trimStart trimEnd split (string separator) repeat padStart padEnd concat replace
  replaceAll (string patterns) toString; numbers: toFixed, toString(radix) for integers.
- array methods: push pop shift unshift slice splice indexOf lastIndexOf includes join reverse concat map filter
  forEach reduce some every find findIndex fill sort (stable; default order by String(x)) at keys entries.

## Semantics made explicit
| JS | Luau output |
|---|---|
| `a + b` number/number | `a + b`; with a string operand `..` with JS number->string (`R.js_numstr`: shortest round-trip, `1e+21`, `1e-7`, `NaN`, `Infinity`, `-0` -> `0`); unknown types `R.js_add` |
| `%` (sign of dividend) | `math.fmod` |
| `\|`, `&`, `^`, `~`, `<<`, `>>`, `>>>` | ToInt32/ToUint32 helpers over `bit32` (`x \| 0` -> `R.js_i32`) |
| truthiness (`0`, `""`, `NaN` falsy) | native when the type is boolean/object/array/function, else `R.js_truthy` |
| `&&` `\|\|` `??` return operands | native `and`/`or` when Luau truthiness agrees, `if`-expression on pure operands, else lazy helper |
| `===` / `!==` | `==` / `~=` (objects by reference, NaN unequal) |
| `==` / `!=` | `== nil` against null/undefined; native for same primitive types; else `R.js_looseeq` (number/string/boolean coercion) |
| arrays 0-based | `a[i]` -> `a[i + 1]` for typed arrays, `R.js_get/R.js_set` when untyped; `.length` -> `#a` |
| object keys are strings | numeric keys converted with `R.js_key` (so `o[1]` and `o["1"]` are one property) |
| `x++` / `+=` on numbers | Luau compound assignment; in expression position an immediately-called closure |
| `console.log` | node's formatting for primitives, `-0`, and short flat arrays/objects |
| `typeof` | `R.js_typeof` |

## Known differences (diagnosed or documented, not hidden)
- `null` and `undefined` are both `nil`: code that distinguishes them, or stores them in arrays (holes, warning), differs.
- for-in / `Object.keys` order: integer keys ascending, then other keys sorted; JS uses insertion order for string
  keys (warning at every for-in). Map and Set keep insertion order exactly.
- strings are byte strings: non-ASCII text has different `length`/indices (warning on non-ASCII literals).
- `console.log` of long/nested arrays or objects does not reproduce node's multi-line `util.inspect` layout.
- `Map.keys()/values()/entries()` return arrays, not iterators (`for-of` and spread behave the same).
- errors caught from the runtime (not `throw`n by the program) are Luau strings, not `TypeError` objects.
- `toFixed` rounds exact binary ties like the C library (round-half-even), JS rounds them up.
- mixed-type relational comparisons (`"a" < 1`) raise in Luau.
- a `for (let ...)` variable captured by a closure is rejected (JS copies it per iteration).

## Rejected with a line-numbered error
DOM/browser APIs (`document`, `window`, `requestAnimationFrame`, `fetch`, ...), timers (`setTimeout`,
`setInterval`, ...: no deterministic shim; drive time from `step()` frames), Node APIs (`require`, `process`,
`Buffer`, `module`, ...), imports, `eval`, `Function`, `with`, `arguments`, `Promise`,
`async`/`await`, generators, `Symbol`, `Proxy`, `Reflect`, `Date`, `Intl`, `JSON`, regular expressions, BigInt,
typed arrays, `Math.random` (non-deterministic: port a seeded PRNG), getters/setters, `#private` members, class
expressions, static blocks, labels, the comma operator, tagged templates, `export default`, `delete` on arrays,
`Function.prototype.apply/bind`, compound assignment / `?.` on targets with side effects, switch fall-through.

## Evidence
- `tests/test_js.py`: lowering unit tests, diagnostics with line numbers, `fixtures/lang/js_semantics.js` (39 output
  lines identical under node and Luau, with checker types trusted and with all-dynamic helpers), example trace.
- `scripts/js_evidence.py examples/js_game --record` -> `examples/js_game/evidence/latest.json`.
