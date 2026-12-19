# C# subset (report/csfront.py) — transformed (V5 §8)

Status: frontend implemented and tested; the example (examples/cs_game) is demonstrated against .NET on 8 suites /
30,920 frames, 10/10 source mutations detected, 95/95 instrumented statements covered (evidence/latest.json).
Not yet run inside Roblox Studio (no studio-playtest.json for this case). This is not a .NET implementation: only the
constructs and System APIs listed here are mapped; everything else is an error diagnostic with its line.

## Pipeline
`report/roslyn/CsDump.cs` is a small helper compiled on first use with the SDK's own `csc.dll` against the Roslyn
DLLs that ship inside the pinned .NET SDK (tools/dotnet, SDK 10.0.405, runtime 10.0.16; no NuGet, no downloads) and
cached under `output/csharp/` (gitignored, together with DOTNET_CLI_HOME). It parses and binds the source with
`CSharpCompilation` against the SDK's reference assemblies and prints the syntax tree as JSON, each node annotated with
the semantic model: type and converted type, conversion kind, resolved symbol (overload resolution included),
constant value, declared symbol. It never executes the analysed program. C# compiler errors are reported as error
diagnostics with their line. `report/csfront.py` lowers the tree to UIR v3 dialect `dyn-1` (validated by
`uir.validate`) and `report/luau_dyn.py` emits Luau; C# runtime semantics live in named helpers (`cs_num`, `cs_str`,
`cs_coll`, `cs_dg`, `cs_class`, `cs_exc`, `cs_console`) registered into `luau_dyn.HELPERS` by csfront (only those a
module uses are emitted).

Reference side (`equivalence.run_cs_trace`, `csfront.run_cs_program`): the original source is compiled by the same
csc with a small harness and run on the pinned runtime with `CultureInfo.InvariantCulture` (formatting is culture
dependent in .NET). This executes the source, so files under `input/` need `reference-build` in the manifest.

## Module contract
The Luau module returns the **public static methods of static classes**, flattened by name (`Game.Step`,
`Game.GetX`, ...); two static classes exporting the same name is an error. The trace harness finds the same methods
by name on the .NET side. Trace step inputs are ints (declare the step parameters as `int`); accessors may return
any number type or bool (bool is recorded as 1/0).

## Supported
| Area | Supported |
|---|---|
| Types | `int`, `uint`, `short`, `ushort`, `byte`, `sbyte`, `char`, `long` (see below), `float`, `double`, `bool`, `string`, enums, classes, structs, interfaces, delegates, single-dimension and jagged arrays, `List<T>`, `Dictionary<K,V>`, `KeyValuePair<K,V>`, `Action<..>`/`Func<..>`/custom delegate types |
| Declarations | namespaces (file-scoped too), nested types, partial types in one file, fields with initializers, `const`/`readonly`, static fields, static constructors, auto-properties, properties with get/set/init bodies, expression-bodied members, methods, overloads (names mangled by parameter types only when a name is overloaded), optional parameters, extension methods declared in the source, operator overloading, enums with explicit values |
| OOP | single inheritance from a source class, `abstract`/`virtual`/`override`, `base.M()`, `base(...)`/`this(...)` constructor chaining, interfaces (dispatch by name; `is`/`as` checks), generic classes and methods (erased; constraints ignored) |
| Statements | blocks, locals, `if`/`else`, `while`, `do`/`while`, `for` (with `continue`), `foreach` over `List<T>`/`T[]`/`Dictionary<K,V>`/`.Keys`/`.Values`/`string`, `switch` on constants (case groups, `default`, early `break`), `break`/`continue`/`return`, `throw`, `try`/`catch` (one catch) |
| Expressions | arithmetic/bitwise/shift/comparison/logical operators, compound assignment, `++`/`--` (prefix/postfix, also inside expressions), `?:`, `??`, `??=` (statement), `?.` and `?.Invoke`, casts, `is T`, `is T name`, `is null`/`not`, `as`, switch expressions with constant/discard arms, string interpolation with alignment and `F`/`D`/`X` formats, lambdas and anonymous methods (closures), method groups, object and collection initializers, `default`, `nameof`, `out var` in `Dictionary.TryGetValue` |
| System APIs | `Console.WriteLine`/`Write` · `Math`/`MathF`: Abs, Min, Max, Clamp, Sqrt, Pow, Floor, Ceiling, Round(x), Truncate, Sign, Sin, Cos, Tan, Asin, Acos, Atan, Atan2, Exp, Log, Log10, Sinh, Cosh, Tanh, constants · `string`: Length, `[i]`, Substring, ToUpper/ToLower, Contains(string), StartsWith, EndsWith, IndexOf, Replace(string,string), Trim(), PadLeft/PadRight, Equals, IsNullOrEmpty, Join(sep, List<string>/string[]) · `List<T>`: Add, AddRange, Insert, RemoveAt, Remove, Clear, Contains, IndexOf, ToArray, Reverse(), Sort(), Sort(Comparison), Find, FindIndex, Exists, TrueForAll, RemoveAll, ForEach, Count, indexer, `new List<T>(collection)` · `Dictionary<K,V>`: Add, indexer, ContainsKey, ContainsValue, Remove(key), TryGetValue, Clear, Count, Keys, Values · `Array.Length`, `Array.Sort` · LINQ on List/array: Any, All, Count, Sum · `ToString()`, `ToString("F2"/"D3"/"X4")`, `Exception.Message`, `object.ReferenceEquals` · exceptions: `new XxxException(message)` from `System` |

## Semantics made explicit (what the generated Luau does)
| C# | Luau |
|---|---|
| `int`/`uint` arithmetic wraps (unchecked, the C# default) | `R.i32(a + b)`, `R.u32(...)`; `*` via `R.imul` (exact 32x32 product mod 2^32, no partial product above 2^53) |
| integer `/` truncates toward zero, `%` takes the dividend's sign, division by zero throws | `R.idiv`, `R.irem` (raise `System.DivideByZeroException`) |
| shifts mask the count (`& 31`), `>>` is arithmetic on `int`, logical on `uint`, `>>>` logical | `bit32.lshift/arshift/rshift` + wrap |
| smaller integer types promote to `int`; `byte b += 10` wraps back | `R.wrapn(x, bits, signed)` on every narrowing conversion and `++`/`--` |
| `(byte)`/`(short)` of an out-of-range `double` | unspecified in C# (unchecked context): .NET gives 44/4464 on Windows x64 but saturates (255/32767) on Linux x64 (CI, 2026-12-19). The port follows the Windows result; do not rely on it. Not part of the fixture. |
| `float` is single precision | every `float` result goes through `R.f32` (string.pack round trip); `double` ops are native |
| float -> integer casts saturate (.NET 9+), NaN -> 0; 8/16-bit targets saturate to int32 then wrap (measured on the pinned runtime) | `R.f2i` (+ `R.wrapn`) |
| constants are folded by Roslyn | emitted as literals (float constants rounded to single precision in Python) |
| `double.ToString()` / `float.ToString()` print the shortest round-trip digits, scientific at exponent >= 17 (double) / >= 9 (float) or <= -5, `E+XX` | `R.dstr`, `R.fstr` (probed against the runtime; covered by the fixture) |
| `Math.Round` rounds halves to even; `Math.Max/Min(double)` propagate NaN | `R.round`, `R.dmax`, `R.dmin` |
| `bool`/`char`/enum/object in strings: `True`/`False`, the character, the member name, `ToString()` or the full type name | `R.bstr`, `utf8.char`, `R.enumname`, `R.ostr` |
| `null` in string concatenation is `""` | `(x or "")` for non-literal strings |
| struct assignment, argument passing, return, boxing and `List` indexer reads copy the value | `R.copy` (nested struct fields copied too) unless the value is fresh (constructor/call result); array elements and fields are variables (mutated in place) |
| class instances are references; virtual calls dispatch on the runtime type | Luau tables with a metatable chain per class; `obj:M()`; `base.M()` -> `Base.M(self)` |
| field initializers run before the base constructor, then the body | `Type.__ctor(self, ...)` runs own initializers, then `Base.__ctor`, then the body; all fields of the hierarchy start at their default (`__alloc`) |
| delegates are immutable invocation lists; `+=`/`-=` combine/remove (last occurrence); `?.Invoke` skips null; invoking null throws | `R.dg`, `R.dcombine`, `R.dremove`, `R.dinvoke(_opt)`; method groups keep their target (`R.dg(obj.M, obj)`) |
| `List<T>.Sort(Comparison)` is .NET's unstable introsort | `R.introsort` is a port of `ArraySortHelper<T>.IntrospectiveSort`, so equal keys end where .NET puts them (fixture: 40 items, 5 keys) |
| `Dictionary` enumerates in slot order; removed slots are reused last-freed-first | `R.newdict` keeps the same slot/free-list layout, so iteration order matches after removals |
| out-of-range list/array/string index, missing dictionary key, null delegate | raise `ArgumentOutOfRangeException`, `IndexOutOfRangeException`, `KeyNotFoundException`, `NullReferenceException` objects with .NET's messages |
| `try`/`catch (T e)` | `pcall`; `R.catch` turns any error into an exception object; a typed catch rethrows other types |
| `for` with `continue` | body inside `repeat ... until true` so `continue` (-> `break`) still runs the incrementors; a real `break` sets a flag |
| `switch` | if/elseif chain on a temporary; wrapped in `repeat ... until true` when a section breaks early |
| expressions with side effects (`x++`, `a = b` inside an expression, `out var`, `is T name`) | immediately-invoked closures; pattern/out variables are declared before the statement |
| `Console.Write` | buffered until the next `WriteLine` (Roblox has no stdout) |

## Rejected (error diagnostic with the line)
unsafe code and pointers, `fixed`, `stackalloc`, `async`/`await`, `lock`, `volatile`, iterators/`yield` (Unity
coroutines need the engine adapter), `goto`/labels, `checked` arithmetic, tuples and deconstruction, `ref`/`out`/`in`/
`params` parameters and `ref` locals (except `out` in `TryGetValue`), indexers, finalizers, `using` statements and
declarations, local functions, records and `with`, nullable value types (`int?`), `decimal`, `ulong`, `dynamic`,
anonymous types, collection expressions `[..]`, ranges and `^i`, throw expressions, pattern `case` labels and `when`,
`finally`, `return`/`break`/`continue` inside `try`/`catch`, more than one `catch`, exception filters, user-defined
conversion operators, events with custom `add`/`remove`, `new` member hiding, inheriting from System types (including
custom exceptions), static fields in generic types (erasure would share them), reflection (`typeof`, `GetType`,
System.Reflection), System.IO, System.Net, System.Threading/Tasks, System.Diagnostics, System.Runtime, System.Text,
`System.Random` (write an own deterministic PRNG), LINQ beyond Any/All/Count/Sum on List/array (query syntax, Select,
Where, OrderBy, ...), composite format strings, number formats other than F/D/X, any other System member (the
diagnostic names it).

## Known differences (documented, not emulated)
- `long` is a Luau double: exact below 2^53, no 64-bit wraparound (a warning is emitted once per module).
- `int.MinValue / -1` and `Math.Abs(int.MinValue)` do not throw `OverflowException`.
- Static initialization runs at module load in source order; .NET initializes each type lazily. Initializers that
  read other types' statics or have side effects may observe a different order.
- Invalid downcasts `(Derived)baseRef` are not checked (`as` and `is` are).
- Modifying a `List` during `foreach` does not throw.
- Non-capturing lambdas are cached by C#, so the same lambda expression evaluated twice yields equal delegates;
  here every evaluation is a new delegate (matters only for `-=` with a lambda).
- Strings are Luau byte strings: `Length`/indexing match .NET only for ASCII (non-ASCII literals get a warning);
  culture-sensitive string APIs behave ordinally.
- Default exception messages are generic ("Exception of type 'X' was thrown."); typed `catch` matches the exact type,
  not its base types (except `Exception`, which catches everything).
- `Math.Sin/Cos/Exp/...` use the C runtime on both sides; results can differ in the last bit across platforms (warning).
- Default `ToString()` of generic types prints the erased name.

## What the Unity adapter (V5 §16) will need from this frontend
- MonoBehaviour lifecycle mapping: a component class becomes a Luau class whose `Awake`/`OnEnable`/`Start` are called
  by the adapter when the GameObject/Instance is created (Start before the first frame), `Update` per
  `RunService.Heartbeat` step, `FixedUpdate` on a fixed-step accumulator (50 Hz default), `LateUpdate` after all
  Updates, `OnDisable`/`OnDestroy` on removal; `OnCollisionEnter/OnTriggerEnter` from Roblox Touched events.
- Inheriting from `MonoBehaviour`/`ScriptableObject` is rejected today (System/UnityEngine base types); the adapter
  must provide a source-level shim of those base classes (fields like `transform`, `gameObject`, `enabled`) so the
  rule "base type defined in the source" holds, or teach `class_header` an allowed external-base list.
- `UnityEngine.Vector2/Vector3/Quaternion/Mathf/Time/Input` need API tables like the `Math`/`List` ones in
  `api_call`/`api_prop` (Vector3 is a struct: the existing copy semantics apply).
- Coroutines (`IEnumerator` + `yield return`) are rejected here; the adapter needs a coroutine lowering (Luau
  coroutines or a state machine).
- `[SerializeField]`/public field values come from the scene/prefab, not from the source: the adapter must assign them
  after `__alloc`/constructor and before `Awake`.
- Unity's frame loop is the step: `Game.Step(...)`-style exports are only for traces; the adapter drives the lifecycle.
