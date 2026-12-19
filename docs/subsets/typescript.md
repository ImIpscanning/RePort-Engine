# TypeScript subset (report/jsfront.py) — transformed (V5 §11)

Status: frontend implemented and tested; the example (examples/ts_game) is demonstrated against node on 8 suites /
33,256 frames (evidence/latest.json). Not yet run inside Roblox Studio (no studio-playtest.json for this case).

## Pipeline
Same frontend as JavaScript (docs/subsets/javascript.md): the official TypeScript compiler API (tools/typescript
5.9.3) parses and type-checks the file (`strict`, ES2022 library, no DOM/Node typings), `report/jsfront.py` lowers to
UIR dyn-1, `report/luau_dyn.py` emits Luau. Everything in the JavaScript subset applies; this page lists what
TypeScript adds. Reference execution: `equivalence.run_ts_trace` transpiles the file with `ts.transpileModule`
(ES2022, ESM; types erased) and runs it under node.

## TypeScript additions
- Type-level syntax is erased after use: interfaces, type aliases, generics (functions, classes, constraints), unions
  (incl. discriminated unions narrowed by `switch`), optional fields/parameters, `readonly`, access modifiers,
  `abstract` classes/members, `implements`, overload signatures, `as`, `!`, `satisfies`, `<T>x`.
- The checker's types drive lowering (numeric `+`, native truthiness, `a[i]` -> `a[i + 1]` on arrays, string/array/
  Map/Set method dispatch). A file with type errors still compiles, with a warning per checker diagnostic, but every
  operation then uses the dynamic JS-semantics helpers (types not trusted).
- `enum` (numeric with reverse mapping keyed like JS property names, string enums, `const enum`): member accesses
  are folded to the checker's constant value; the enum object is still emitted for `E[value]` lookups.
- parameter properties (`constructor(public x: number)`): assigned before field initializers, after `super(...)` in
  derived classes (same order as tsc with ES2022 class fields).
- class fields without initializer are defined as `undefined` (ES2022 `[[Define]]` semantics, as tsc emits for
  target ES2022); `declare` fields emit nothing.

## Rejected (in addition to the JavaScript list)
`namespace`/`module` declarations, ambient `declare` statements (they provide no value at run time), decorators,
imports/`import =`, `export =`/`export default`, accessors in classes or object literals.

## Luau type annotations
Not emitted. The checker's types are used to choose the lowering, not written to the output: the generated modules
type-check with 0 errors in their own (non-strict, `--!nolint`) mode under luau-analyze, but forcing `--!strict` on
them reports ~240 errors (helpers and untyped locals). Emitting annotations needs dyn-1 to carry types (a new node
field in luau_dyn.py, which is shared with the Python/Lua frontends) and is left as follow-up work.

## roblox-ts evaluation (V5 §11) — researched 2026-12-17, not installed
Sources (fetched 2026-12-17): npm registry `roblox-ts` (latest 3.0.0, published 2024-09-12; dist-tag `next`
3.0.0-dev-0aa2f7a; MIT; depends on `typescript` pinned to `=5.5.3`, `@roblox-ts/luau-ast`,
`@roblox-ts/rojo-resolver`, `@roblox-ts/path-translator`), GitHub API for `roblox-ts/roblox-ts` (MIT, not archived,
last push 2026-12-17), the repository README ("A TypeScript-to-Luau Compiler for Roblox"; used by large Roblox games)
and its diagnostics table `src/Shared/diagnostics.ts` (master). Typings: `@rbxts/types` 1.0.966 (MIT) and
`@rbxts/compiler-types` 3.0.0-types.0 (MIT) on npm.

What it is: a compiler for TypeScript written *for Roblox*. Projects are rbxtsc projects (tsconfig with the
`@rbxts` type roots, Rojo project file, `@rbxts/*` npm packages for Roblox APIs and libraries); code calls Roblox
services through the typings and compiles to Luau plus a small runtime library. Its own diagnostics show the
deliberate language restrictions: no `null` (use `undefined`), no `==`/`!=`, no `any` values, no `var`, no for-in, no
getters/setters, no regex, no labels, no unary `+`, relational operators only on numbers/strings, no `arguments`,
`globalThis` or `prototype`. Behaviour then follows Roblox/Luau conventions rather than full JS semantics.

Conclusion — when RePort defers to roblox-ts and when it uses its own frontend:
- **Defer to roblox-ts** (recommend it, do not reimplement it) for TypeScript written for Roblox: code that imports
  `@rbxts/*`, uses Roblox services/Instances, or already has an rbxtsc project. That code already satisfies
  roblox-ts' restrictions and targets the Roblox API, which RePort's frontend does not model. RePort would only add
  the Rojo/Studio packaging, and must ask before installing it (tools.lock.json policy).
- **Use RePort's frontend** for existing game TypeScript/JavaScript written for browsers or node (the porting case):
  it allows `null`, `==`, `any`, `var`, for-in, unary `+`, and reproduces JS number/string/truthiness semantics with
  helpers, proven by executed traces against node. Platform APIs (DOM, timers, Node) are diagnosed and moved to the
  hand-written host, which roblox-ts would equally require.
- Not integrated now: roblox-ts pins TypeScript 5.5.3 while RePort pins 5.9.3, and its input contract (rbxts
  project + typings) differs from RePort's (one authorized source file + trace). A future adapter could detect
  `@rbxts` imports and route the project to an installed rbxtsc after user approval. This is an evaluation from
  documentation and source listings only: roblox-ts was not installed or executed here, so no compatibility
  numbers are claimed for it.

## Evidence
- `tests/test_js.py`: `fixtures/lang/ts_semantics.ts` (interfaces, enums, const enum, generics, discriminated
  unions, abstract classes, parameter properties, Map, optional chaining; identical under node and Luau with typed
  and with dynamic lowering), the ts_game trace reaching the Won phase, mutation detected.
- `scripts/js_evidence.py examples/ts_game --record` -> `examples/ts_game/evidence/latest.json`.
