extends Node
# GDScript semantics fixture (CC0-1.0): every printed line must be identical in Godot 4.8 and in the generated Luau.

signal ping(n)

enum Mode {OFF, SLOW = 4, FAST}
enum {LOW, HIGH}

const LIMIT: int = 5
const HALF := 0.5

var counter: int = 0
var total := 0.0
var names: Array = ["a", "b"]
var table := {"x": 1, "y": 2}
var heard: Array = []


func _ready() -> void:
	ping.connect(_on_ping)
	ints_and_floats()
	vectors()
	containers()
	control_flow()
	text()
	signals_and_calls()


func ints_and_floats() -> void:
	var a: int = 7
	var b: int = -7
	print(a / 2, " ", b / 2, " ", a % 3, " ", b % 3, " ", a / 2.0, " ", 2 ** 10, " ", 7.0 / 2)
	var f: float = 3
	print(f, " ", f / 2, " ", 1.0 / 3.0, " ", 0.1 + 0.2, " ", 1e20, " ", 2.5e-7, " ", 123456789.123, " ", -0.0001)
	var g := 10
	g /= 4
	g += 1
	var h: int = 2.9
	print(g, " ", h, " ", int(-2.7), " ", int(2.7), " ", float(3), " ", roundi(2.5), " ", round(-2.5), " ", floori(-2.5))
	print(abs(-3), " ", absf(-2.5), " ", sign(-2.5), " ", sign(4), " ", mini(3, 9), " ", maxf(1.5, 0.5), " ", clampi(12, 0, 10))
	print(lerp(1.0, 3.0, 0.25), " ", move_toward(5.0, 0.0, 2.0), " ", fposmod(-1.5, 1.0), " ", posmod(-7, 3), " ", fmod(7.5, 2.0))
	print(sqrt(2.0), " ", PI, " ", is_equal_approx(1.0, 1.000001), " ", is_zero_approx(0.00001), " ", deg_to_rad(180.0))
	print(LIMIT * 2, " ", HALF * 3, " ", Mode.FAST, " ", HIGH, " ", Mode.SLOW + LOW)


func vectors() -> void:
	var v := Vector2(0.1, 1.0 / 3.0)
	print(v, " ", v.x, " ", Vector2(3, 4).length(), " ", Vector2(3, 4).normalized(), " ", Vector2(1, 1).normalized().x)
	var w := Vector2(1, 2) * 0.1 + Vector2.RIGHT
	w.y -= 0.25
	print(w, " ", w.y, " ", -w, " ", w * Vector2(2, 3), " ", w / 4, " ", w == Vector2(1.1, -0.05), " ", w.dot(Vector2(2, 2)))
	var p := Vector3(1, 2, 3)
	var q := p
	q.z = 9.5
	print(p, " ", q, " ", p.cross(Vector3.UP), " ", p.distance_to(q), " ", p.lerp(q, 0.3), " ", p.move_toward(q, 1.0))
	print(Vector3(1e10, 2.5, 1e-8), " ", Vector3.FORWARD, " ", Vector2(123456.7, -0.000001), " ", (p - q).length_squared())


func containers() -> void:
	var a := [3, 1, 2]
	a.append(10)
	a.sort()
	a.push_front(-1)
	print(a, " ", a.size(), " ", a[-1], " ", a.has(2), " ", a.find(10), " ", a.back(), " ", 2 in a)
	a.remove_at(0)
	a.erase(10)
	print(a, " ", a.pop_back(), " ", a, " ", a.is_empty(), " ", [1, 2] == [1, 2], " ", names + ["c"])
	var d := {"x": 1}
	d["y"] = 2
	d["x"] = 5
	d.erase("x")
	d["x"] = 1
	print(d, " ", d.keys(), " ", d.size(), " ", d.has("y"), " ", d.get("q", 9), " ", "y" in d, " ", table.x)
	var s := 0
	for k in d:
		s += d[k]
	for item in names:
		print("item ", item)
	print(s, " ", len(names), " ", len("hello"), " ", range(2, 8, 3))


func control_flow() -> void:
	var acc: int = 0
	for i in range(10):
		if i == 2:
			continue
		if i == 7:
			break
		acc += i
	for j in 3:
		acc += j * 100
	for k in range(6, 0, -2):
		acc += k
	var n := 0
	while n < LIMIT:
		n += 2
	print(acc, " ", n)
	for x in [1, 4, 6, 9]:
		match x:
			1, 6:
				print("one or six ", x)
			4:
				print("four")
			_:
				print("other ", x)
	var m := Mode.FAST
	match m:
		Mode.OFF:
			print("off")
		Mode.FAST:
			print("fast")
	print(1 if acc > 10 else 2, " ", not 0, " ", 2 and 3, " ", 0 or false, " ", (1 if [] else 0), " ", (1 if Vector2.ZERO else 0), " ", bool(0.5))


func text() -> void:
	print("Score: %d" % 42, " ", "%s-%s" % ["a", "b"], " ", "%05d|%-4d|%x" % [42, 7, 255], " ", "%.3f" % 3.14159)
	var s: String = "Hello World"
	print(s.length(), " ", s.to_upper(), " ", s.substr(6, 3), " ", s.begins_with("He"), " ", s.find("o"), " ", s.contains("lo W"))
	print(str(1, 2.0, "x", true), " ", str(null), " ", "a" + "b", " ", s.split(" "), " ", "7".to_int() + 1)


func signals_and_calls() -> void:
	ping.emit(1)
	emit_signal("ping", 2)
	var cb := _on_ping
	cb.call(3)
	counter = add_twice(4)
	total += HALF
	print(heard, " ", counter, " ", total, " ", ping.is_connected(_on_ping), " ", twice_default())


func _on_ping(n: int) -> void:
	heard.append(n * 10)


func add_twice(x: int, y: int = 1) -> int:
	return x + x + y


func twice_default(v: float = 2.25) -> float:
	return v * 2
