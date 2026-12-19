# GDScript subset (report/gdfront.py), V5 §18

Status: frontend implemented and tested against Godot 4.8-stable (headless). `fixtures/lang/gd_semantics.gd` prints
28 lines that are identical in Godot and in the generated Luau (tests/test_godot.py, live comparison). Both Godot
examples (examples/godot_2d, examples/godot_3d) are demonstrated frame by frame against the original project running
in Godot (see docs/adapters/godot.md). Not yet run inside Roblox Studio.

## Pipeline
Godot ships no AST dump, so `gdfront.py` has its own tokenizer (indentation -> INDENT/DEDENT, bracket continuation,
`\` continuation, `$Path` / `$"Path"` node tokens, r/&/^ string prefixes) and a recursive-descent parser with GDScript 4
precedence (`**` above unary minus and left-associative, `as` lowest). Lowering goes to UIR v3 dialect `dyn-1`
(validated by `uir.validate`); `luau_dyn.py` emits Luau. Runtime helpers (`gd_core`, `gd_node`, `gd_game`) are
registered into `luau_dyn.HELPERS` with `setdefault`; the module needs nothing else at run time.

`compile_gd(src, name) -> (luau | None, uir_doc | None, diagnostics)`. A syntax error is one fatal diagnostic; every
unsupported feature is an `error` diagnostic with its line and the module is not emitted.

Standalone module shape: `{class, new, instance, <public methods>}`. `instance()` creates one node, runs
`_ready`, and the public (non-underscore) methods are exported as plain functions on that instance. This is the
contract of `report test` for a `.gd` entry: `step(...)` and the getters are methods of the script.

## Supported
- `extends` a node type: Node, Node2D, Sprite2D, Marker2D, Camera2D, Polygon2D, Node3D, MeshInstance3D, Marker3D,
  Camera3D, DirectionalLight3D, OmniLight3D, Control, Label, ColorRect (or none = RefCounted). `class_name`.
- `var` / `const` with optional static types and `:=`; typed defaults (0, 0.0, false, "", Vector2(), [], {}).
  `@export*` (value overridable from the .tscn), `@onready` (initialized right before the node's `_ready`),
  `@warning_ignore`; `@tool` is ignored with an info.
- `func` with typed params, defaults and `-> T`; int-typed params/vars/returns truncate a float (Godot converts).
- `signal` declare / `name.emit(...)` / `emit_signal("name", ...)` / `name.connect(method)` /
  `connect("name", method)`; `disconnect`, `is_connected`; callables of the same object (`_on_x`, `self._on_x`,
  `.call()`). Emission order = connection order; connecting twice errors as in Godot; freed targets are skipped.
- named and anonymous `enum` (values inlined as ints), `match` with literal/constant patterns, comma lists and `_`,
  `if/elif/else`, `while`, `for` over `range(...)`, an int, an Array, a Dictionary (keys, insertion order) or a String,
  `break`, `continue`, ternary `a if c else b`, `and/or/not` (`&& || !`), `in` / `not in`, `as NodeType`.
- Arrays (reference type, negative indices, bounds errors) with size, is_empty, append/push_back, push_front,
  pop_back/pop_front, insert, remove_at, erase, has, find, count, clear, front, back, duplicate, sort, reverse, max,
  min. Dictionaries are insertion-ordered (erase + reinsert moves the key to the end, like Godot) with has, get,
  keys, values, erase, size, is_empty, clear, duplicate, and `d.key` access. `==` on arrays/dictionaries is structural.
- Vector2 / Vector3: constructors, constants (ZERO, ONE, LEFT, RIGHT, UP, DOWN, FORWARD, BACK), `+ - * /`, unary
  minus, `==`, `.x/.y/.z`, length, length_squared, normalized, dot, cross, distance_to, distance_squared_to, lerp,
  move_toward, abs, floor, ceil, round, is_zero_approx, is_equal_approx.
- Numbers: `/` int/int truncates (division by zero is an error), `%` on ints is C fmod, `**`, int(), float(), abs,
  sign, floor/ceil/round (+ f/i variants), min/max/clamp (+ i/f), lerp, move_toward, fmod, fposmod, posmod, sqrt, pow,
  trig, exp, log, deg_to_rad, rad_to_deg, is_equal_approx, is_zero_approx, PI, TAU, INF, NAN. Bit ops (warning: bit32).
- Text: `str(...)` and `print(...)` (concatenation, no separator, all arguments evaluated before conversion),
  `"fmt" % args` with %s %d %x %o %c %f and flags/width/precision, String length, to_upper, to_lower, substr,
  begins_with, ends_with, find, contains, to_int, to_float, is_empty, split, strip_edges, repeat.
- Node API: `$Child/Path`, `get_node("Rel/Path")`, `has_node`, `..` segments, get_parent, get_children, get_child,
  get_child_count, queue_free (freed at the end of the physics / process pass, like Godot's delete queue),
  is_queued_for_deletion, set_process, set_physics_process, is_instance_valid; properties name, position, rotation
  (float32), scale, visible, global_position (read; error if an ancestor is rotated/scaled), Label.text.
- `Input.is_action_pressed`, `Input.get_axis`, `Input.get_action_strength` (digital actions set by the host / trace).
- Callbacks: `_init` (no params), `_ready` (children first), `_physics_process(delta)` then `_process(delta)` per
  frame in tree order, at a fixed 60 Hz step (delta = 1/60).

## Semantics notes (measured against Godot 4.8)
- int vs float: Luau numbers carry no int/float tag, so the frontend tracks static types (literals, annotations,
  `:=`, member and return types, `delta` of the process callbacks is float). A `/` whose operands are neither float nor
  both int is an **error** (add a type); float `%` is an error (Godot rejects it too).
- Vector components are float32 (Godot's real_t); every component operation and method intermediate is rounded with
  `string.pack("<f")` in the order Godot's C++ evaluates it. Scalars are converted to float32 before vector ops.
  Result: the 3D example matches Godot bit for bit over 18,420 frames.
- Vectors are immutable Luau tables: `v.x = 1` / `position.x += 1` rebind `v` / `self.position` (value semantics).
- float text: Godot's rule (14 decimals for float64, 6 for float32 vector components, trailing zeros stripped, ".0"
  kept for integral values). Values whose type is not known statically (Variant, Array/Dictionary elements) print
  integral floats as ints: warning at compile time.
- Truthiness follows Godot (0, 0.0, "", [], {}, null, Vector2.ZERO, freed objects are false); `and`/`or` return bool.
- ints are exact below 2^53 in Luau; Godot wraps at 64 bits. Not emulated (documented, no per-site diagnostic).
- `match` compares values; Godot also requires the types to agree (1 vs 1.0). A statically known mismatch is an error,
  an untyped subject with numeric patterns is a warning.
- `null` inside Arrays/Dictionaries is rejected (compile-time error for literals, run-time error otherwise): Luau
  tables cannot hold nil.
- String functions are byte-based except `length` (UTF-8 aware); non-ASCII substr/find indices may differ.
- `%f` formatting uses Luau's C formatter: exact half-way cases may round differently from Godot.

## Not supported (located error diagnostics)
await/coroutines, lambdas, inner classes, inheritance from another script (`extends "res://..."`), `super`, static
func/var, property setters/getters, `is` type tests, `preload`/`load`, engine singletons (Engine, OS, Time,
ProjectSettings, ...), autoloads and global `class_name` references, `get_tree()`/viewport access, absolute or unique
(`%Name`) node paths, non-literal `get_node` paths, `add_child` and scene instancing at run time, physics bodies and
their methods (`move_and_slide`, ...), areas, timers, tweens, animation and audio nodes, `Input.is_action_just_pressed`
(depends on engine frame counters), randomness (`randi`, `randf`, ...), virtual callbacks other than the four above
(`_input`, `_enter_tree`, `_draw`, `_notification`, ...), Vector2i/Vector3i/Color/Transform types in scripts, match
binding/array/dictionary patterns and guards, deferred or bound signal connections.
