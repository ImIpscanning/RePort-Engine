# C++ subset (report/cppfront.py) — transformed (V5 §7)

Parser: Clang's own semantic AST (`clang++ -std=c++17 -fsyntax-only -Xclang -ast-dump=json`, tools/llvm-mingw).
Clang does name lookup, overload resolution, template instantiation and inserts every implicit conversion; the
frontend lowers that typed tree to UIR dyn-1 and `report/luau_dyn.py` emits Luau. No text substitution (the source
text is read only to see whether a member call was written qualified, `Base::f()`, which the JSON dump omits).

The AST pass runs against RePort's declaration-only standard headers (`SHIM` in cppfront.py, `-nostdinc -nostdinc++`):
they declare exactly the supported library surface, so anything else is a clang error with its line. The reference
build uses the real libc++ headers. Target model: x86_64-w64-mingw32 (LLP64: `long` is 32-bit).

## Supported
| Area | Supported |
|---|---|
| Types | `bool`, `char`/`signed char`/`unsigned char`, `short`, `int`, `long` (32-bit), `long long`, all `unsigned` variants, `<cstdint>` fixed-width types, `float`, `double`, enums, `enum class`, classes/structs, `T[N]` and `T[N][M]`, `std::array<T,N>`, `std::vector<T>` |
| Declarations | globals (module locals), locals with block scoping, `const`/`constexpr`, namespaces (flattened `ns_name`), `using`, typedefs, `auto` |
| Functions | free functions, overloading (names mangled by parameter types), default arguments, recursion, prototypes, function templates (each clang instantiation emitted as `name__types`) |
| Classes | fields with in-class initializers, constructors with init lists, implicit default/copy/move constructors and copy assignment, methods, `const` methods, static methods and static data members, single public inheritance, `virtual`/`override`/pure virtual (dispatch `obj:m()`), non-virtual calls and `Base::f()` qualified calls (static dispatch `Class.m(obj)`), operator overloading (member and free: `+ - * / == < += [] ()` ...), user conversion operators, empty or defaulted destructors |
| References | `T&`/`const T&` to class objects, vectors and arrays alias the same table (parameters, locals, returns, range-for); `const T&` to a scalar is passed as a value |
| Statements | `if`/`else` (incl. C++17 init), `while`, `do`/`while`, `for`, range-`for` over vector/array/C array, `break`, `continue`, `switch` (case groups, `default`, each non-empty case ending in `break`/`return`/`continue`), `return`, `++`/`--`/assignments/compound assignments as statements, comma in for-increments |
| Expressions | arithmetic, comparison, logical, bitwise and shifts (32-bit), `?:`, C-style/functional/`static_cast` numeric casts, aggregate and brace initialization, `std::initializer_list` for vectors |
| Library | `<vector>`: push_back, pop_back, size, empty, clear, resize, `[]`, at, front, back · `<array>`: `[]`, at, size, front, back, fill · `<cmath>`: sqrt, fabs, abs, floor, ceil, round, trunc, fmod, pow, sin, cos, tan, asin, acos, atan, atan2, exp, log, log10 · `<algorithm>`: min, max, clamp (numbers) · `<utility>`: swap (objects) · `<cstdio>`: printf (`%d %i %u %c %s %f %e %g %x %o`, flags/width/precision; length modifiers dropped) · `<climits>` · `<cstddef>` · `<cstdint>` |

## Semantics made explicit (what the generated Luau does)
| C++ | Luau |
|---|---|
| integer `/` truncates toward zero, `%` has the dividend's sign | `R.idiv`, `R.imod` (error on division by zero) |
| unsigned 32-bit (and narrower) arithmetic wraps | `% 2^bits`; `*` via `R.umul32` (exact 32x32 product mod 2^32) |
| narrowing integer conversions | wrap to the target width (`R.s32`, `% 2^n`); folded for literals |
| signed overflow | **not emulated** (undefined behaviour in C++); the reference is compiled with `-fsanitize=signed-integer-overflow,integer-divide-by-zero,float-cast-overflow -fsanitize-trap=all`, so a trace that overflows fails on the reference side instead of silently differing |
| `float` is IEEE single | every float operation and conversion rounds through `R.f32` (`string.pack("<f")`); literals rounded at compile time |
| `double` | Luau number (same IEEE double); reference built with `-ffp-contract=off` |
| float -> int truncates | `R.trunc` |
| `bool` <-> int | clang's conversions become `x ~= 0` / `if b then 1 else 0`; bools are Luau booleans |
| IEEE `-0` from integer ops | `0 - x` for negation, `a * b + 0`, helpers add `+ 0`: integers never become `-0` |
| object copy (copy constructor, by-value parameter, `vector` copy) | `R.copy`: deep copy keeping the (static) class |
| object assignment (implicit `operator=`), `std::swap` | `R.assign`: in-place copy, so references to the object see it |
| returning a by-value local | returned without copy (it dies at the return) |
| `vector[i]`, `array[i]`, `a[i]` | `t[i + 1]` (unchecked, like C++; out of range reads `nil`) |
| `.at(i)` | `t[R.ati(i, n)]`: raises `std::out_of_range` |
| default construction | implicit constructor `C.__init0` zero-fills scalars (C++ leaves them indeterminate); user constructors `C.__ctorN` |
| C++ evaluation order of call arguments (unspecified) | left to right |
| `printf` | `R.printf`: buffered, one Roblox `print` per completed line |

## Known differences (reported as warnings or documented)
- 64-bit integers (`long long`, `size_t`, `uint64_t`) are exact only below 2^53; unsigned 64-bit wrap is approximated
  (`% 2^64` in doubles). Warning `64-bit integer arithmetic ...` with the first line.
- `sin cos tan asin acos atan atan2 exp log log10 pow`: libm and Luau are not correctly rounded and may differ in the last
  bit (warning per function).
- A `const T&` to a scalar is a snapshot: if the referent changes during the reference's lifetime the port does not see it.
- Static members and the module's globals live in the generated ModuleScript; every `require` shares one instance.
- Copy-assigning a derived object into a base object keeps the extra fields in the table (slicing is not modelled; the
  static class is used for dispatch on copies).
- `long double` is treated as `double`.
- Luau limits: about 200 module-level names (functions + classes + globals) per module.

## Rejected with a line-numbered error
Raw pointers (variables, parameters, members, returns, `&x`, `*p`, `->` on non-`this`, pointer arithmetic, `nullptr`,
array-to-pointer decay), `new`/`delete`, non-const references to scalars, reference members, `try`/`throw`, `goto`,
unions, bit-fields, multiple and virtual inheritance, class templates (other than vector/array), member function
templates, nested and local classes, anonymous namespaces, lambdas and function pointers, static locals, `main(argc,
argv)`, variadic functions, `++`/`--`/assignment inside expressions, the comma operator outside for-increments,
`sizeof`/`alignof`, `reinterpret_cast`/`const_cast`/`dynamic_cast`, destructors with a body, delegating constructors,
switch fallthrough between non-empty cases, iterators (`begin()`/`end()` outside range-for), strings other than
printf literals, functions declared but not defined in the file (all OS/libc calls), and every header outside the
list above (`<iostream>`, `<string>`, `<cstdlib>`, `<windows.h>`, `<thread>`, ...).

## Evidence
`fixtures/lang/cpp_semantics.cpp` prints the same 29 lines under clang++ and the generated Luau (tests/test_cpp.py).
`examples/cpp_game` (original, CC0) is compared frame by frame against the clang++-built original by
`scripts/cpp_evidence.py`; see its README and `evidence/latest.json`.
