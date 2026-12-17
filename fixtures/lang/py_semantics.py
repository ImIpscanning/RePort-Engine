# Python semantics fixture (CC0): CPython and the generated Luau must print the same lines.
import math
class Vec:
    def __init__(self, x, y=0):
        self.x = x
        self.y = y
    def length(self):
        return math.sqrt(self.x * self.x + self.y * self.y)
class Vec3(Vec):
    def __init__(self, x, y, z):
        Vec.__init__(self, x, y)
        self.z = z
xs = [3, -1, 4, 1, -5, 9]
def demo():
    out = []
    for i, v in enumerate(xs):
        if v % 2 == 0 or v < 0:
            out.append(v // 2)
    print(out, len(out), xs[-1], xs[1:3], -7 // 2, -7 % 3, 7 / 2, 2 ** 10)
    sq = [v * v for v in xs if v > 0]
    print(sq, sum(sq), max(sq), min(xs), 0 or "z", [] or 5, 3 and 4, None is None)
    d = {"a": 1, "b": 2}
    d["c"] = d.get("a") + d["b"]
    print(d["c"], "b" in d, 4 in xs, f"v={xs[0]:.2f}|{len(xs):3d}|{xs}")
    v = Vec3(3, 4, 12)
    print(int(v.length()), isinstance(v, Vec), round(2.5), round(3.5), int(-2.7))
    a, b = 1, 2
    a, b = b, a
    t = 0
    for k in range(10, 0, -3):
        t += k
    print(a, b, t, "abc"[1], "x" * 3, [0] * 3)
    try:
        xs[10]
    except Exception as e:
        print("caught")
demo()
