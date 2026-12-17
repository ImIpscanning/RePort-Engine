# Supported language subsets

## C (report/compiler.py) — transformed
Supported: `int long short char bool float double void const`; functions, prototypes, recursion, forward calls;
global variables (become module-level `local`s); locals; `if/else`, `while`, `for`, `break`, `return`;
`= += -= *= /= %=`, `x++`/`++x` as statements; `+ - * / %`, comparisons, `&& || !`, unary minus, casts.

Semantics preserved explicitly:
| C | Luau output |
|---|---|
| int `/` truncates toward zero | `__c_idiv` |
| int `%` sign of dividend | `__c_imod` |
| float → int conversion truncates | `__c_trunc` |
| 0 is false | conditions emitted as `x ~= 0` |
| comparison yields int 0/1 | `(if c then 1 else 0)` |
| uninitialized local | 0 (diagnostic emitted) |
| Luau keyword as identifier | suffixed `_` |

Global one-dimensional arrays (IR 0.2.0): `const int t[N] = {...};` and writable `int a[N];` (missing initializers
zero-filled, size inferred from the list when `N` is omitted); `a[i]` reads; `a[i] = v` and compound `a[i] += v`
(the index expression is evaluated once). C index `i` becomes Luau `i + 1`. Hex literals `0x..`. Initializers must be
constants; assigning to a `const` array and float indices are errors. Out-of-range indices are NOT checked: C reads
adjacent memory, Luau reads `nil` (info diagnostic per array). Tested by `fixtures/lang/arrays.c` (C vs Luau).

Known differences (reported as diagnostics): no 32-bit overflow wrap (exact below 2^53); division by zero gives inf/nan.
Rejected with a line-numbered error: pointers, local arrays, multi-dimensional arrays, structs, unions, enums, typedef, switch, goto, continue, do/while,
`unsigned`, `static`, `sizeof`, assignment/increment inside expressions, calls to functions not defined in the file (incl. libc).

## Shared: Universal IR v3, dialect dyn-1 (report/uir.py, report/luau_dyn.py)
Python and Lua lower to the same dynamic-language IR (`dyn-1`), validated by `uir.validate`; one emitter writes Luau.
Language differences the emitter cannot settle statically become named helpers emitted into the module (only those
used). The generated module needs nothing at run time besides itself. Helper parameters are typed `any` so the Roblox
type check (luau-lsp) reports 0 errors on the examples.

## Python (report/pyfront.py) — transformed (V5 §9)
Parser: CPython's own `ast`. Supported: module-level functions and variables, classes with single inheritance from a
class in the same module (`Base.method(self, ...)`, no `super()`), default parameter values, int/float/str/bool/None,
lists, tuples (as lists), dicts, `if/elif/else`, `while`, `for` over `range` (literal step) / lists / strings /
`enumerate` / `dict.items()` / tuple unpacking, `break`/`continue`, augmented assignment, slicing without step, list
comprehensions (one `for`, one `if`), lambdas, f-strings (`d`, `f`, `x` specs with width/precision), `try/except`
(bare or `Exception`, one handler) / `finally`, `raise`, `assert`, `import math`, builtins print len range int float str
repr abs min max sum round isinstance enumerate list bool dict.

Semantics preserved explicitly:
| Python | Luau output |
|---|---|
| 0-based indices, negative indices, IndexError/KeyError | `R.getitem` / `R.setitem` |
| `/` true division, `//` floor, `%` floor-mod, `**` | `/`, `math.floor(a / b)`, `%` (Luau's % floors), `^` |
| `and`/`or` return operands with Python truthiness | `R.and_` / `R.or_` (lazy right side); plain when both sides are boolean |
| truthiness of 0, "", [], {} in conditions | `R.truthy` unless the condition is statically boolean |
| `==` on lists/dicts (structural), `is` (identity) | `R.eq`, `rawequal` |
| `+`/`*` on str and list | `..`, `R.add`, `R.mul` |
| `round` (half to even), `int()` (truncation) | `R.round`, `R.int` |
| `print`/`str` formatting of None/True/lists/dicts | `R.print`, `R.str` |

Known differences: int and float are not distinguished (3.0 prints as `3`); integers are exact below 2^53 (a constant
multiplier ≥ 2^21 raises a warning); bit operations are 32-bit (`bit32`); dict iteration order is unspecified (warning);
`list.sort` is not stable (warning); a `None` stored in a list or dict drops out of the Luau table (warning);
ZeroDivisionError becomes inf/nan. Rejected with a line-numbered error: imports other than `math`, `*args`/`**kwargs`/
keyword arguments (except `sort(key=, reverse=)`), decorators, nested comprehensions, generators/`yield`, `super()`,
multiple inheritance, `%`-formatting, chained assignment, `while/for ... else`, typed `except` clauses.
Evidence: `fixtures/lang/py_semantics.py` (CPython vs Luau output identical), `examples/python_game`.

## Lua (report/luafront.py) — transformed (V5 §6)
Own recursive-descent parser for Lua 5.4 syntax (accepts 5.1/5.2/5.3/LuaJIT source): long strings/comments, all escapes
(`\x`, `\ddd`, `\z`, `\u{}`), hex and hex-float numbers, `//`, bitwise operators, attribs, `goto`/labels, method
definitions, varargs, table constructors (field order kept so a trailing call/`...` still expands). Metatables,
closures, coroutines, generic `for`, `pcall`/`error`, string patterns map one to one (Luau is Lua 5.1-based).

| Lua | Luau output |
|---|---|
| `& \| ~ << >>`, unary `~` (5.3) | `bit32.band/bor/bxor/lshift/rshift/bnot` (warning: 32-bit) |
| `goto continue` with `::continue::` ending the loop body | `continue` |
| `<const>` | plain local |
| hex float `0x1p4`, hex integers ≥ 2^63 (wrap) | decimal / float (warning) |
| `table.getn(t)`, `math.mod`, `string.gfind` (5.1) | `#t`, `math.fmod`, `string.gmatch` |
| LuaJIT `bit.*` | `bit32.*` (warning: unsigned) |
| `print`, `tostring` number formatting (`%.14g`, `inf`, `nan`) | `R.lua_print`, `R.lua_tostring`; arguments that are floats by construction (`/`, `^`, float literals, `math.sqrt`…) keep their `.0` (`R.lua_fstr`) |

Known differences: no integer subtype (a float held in a variable prints without `.0`; integers exact below 2^53; no
64-bit wraparound); `..` on numbers uses Luau's formatting. Rejected with a line-numbered error: other `goto`/labels,
`<close>`, `_ENV`, `setfenv`/`getfenv`, `load`/`loadstring`/`dofile`/`loadfile`, `module()`, `io.*`,
`os.exit/execute/getenv/remove/rename/tmpname`, `string.dump`, `math.type/maxinteger/mininteger/ult`,
`collectgarbage` other than `"count"`, `ffi`, `jit`. Multi-file `require` is not mapped yet (single-module projects).
Evidence: `fixtures/lang/lua_semantics.lua` (Lua 5.4.9 vs Luau output identical), `examples/lua_game`.
Info: math.random determinism.

## Everything else — no transformer (detector reports "No transformer for: …").
