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

## Lua — copied + diagnostics
Errors: goto/labels, loadstring/load/dofile, io/os process APIs, 5.3 bitwise ops. Warnings: setfenv/getfenv, string-path require.
Info: math.random determinism.

## Everything else — no transformer (detector reports "No transformer for: …").
