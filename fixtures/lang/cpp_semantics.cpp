// C++ semantics fixture (CC0, RePort Engine): every line of output must be identical when compiled with clang++
// and when transformed to Luau (tests/test_cpp.py). Each block exercises one rule of docs/subsets/cpp.md.
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <vector>
#include <algorithm>

namespace geo {
struct Vec2 {
    int x = 0, y = 0;
    Vec2() {}
    Vec2(int x_, int y_) : x(x_), y(y_) {}
    Vec2 operator+(const Vec2& o) const { return Vec2(x + o.x, y + o.y); }
    Vec2& operator+=(const Vec2& o) { x += o.x; y += o.y; return *this; }
    bool operator==(const Vec2& o) const { return x == o.x && y == o.y; }
    int dot(const Vec2& o) const { return x * o.x + y * o.y; }
};
Vec2 operator*(const Vec2& a, int k) { return Vec2(a.x * k, a.y * k); }
}  // namespace geo

using geo::Vec2;

struct Shape {
    int id = 0;
    static int created;
    Shape() { created++; }
    virtual ~Shape() = default;
    virtual int area() const { return 0; }
    int describe() const { return id * 1000 + area(); }  // non-virtual calling virtual
    int kind() const { return 1; }
};
int Shape::created = 0;

struct Rect : Shape {
    int w, h;
    Rect(int w_, int h_) : w(w_), h(h_) { id = 2; }
    int area() const override { return w * h; }
    int kind() const { return 2; }  // hides, does not override
};

struct Square : Rect {
    explicit Square(int s) : Rect(s, s) { id = 3; }
    int area() const override { return Rect::area() + 1; }  // qualified call: static dispatch
};

enum class Mode { Idle, Run = 5, Jump };
enum Color { Red, Green = 7, Blue };

template <typename T>
T clamp3(T v, T lo, T hi) { return v < lo ? lo : (v > hi ? hi : v); }

int sum_vec(const std::vector<int>& v) {
    int s = 0;
    for (int x : v) s += x;
    return s;
}

void grow(std::vector<Vec2>& v, int n) {
    for (int i = 0; i < n; ++i) v.push_back(Vec2(i, -i));
}

int classify(int n) {
    switch (n % 4) {
        case 0: return 10;
        case 1:
        case -1: return 11;
        case 2: { int t = n * 2; return t; }
        default: break;
    }
    return -1;
}

uint32_t lcg(uint32_t s) { return s * 1664525u + 1013904223u; }

int main() {
    // integer division and remainder truncate toward zero
    printf("div %d %d %d %d\n", 7 / 2, -7 / 2, 7 / -2, -7 / -2);
    printf("mod %d %d %d %d\n", 7 % 3, -7 % 3, 7 % -3, -7 % -3);
    int z = 0 * -5;
    printf("negzero %d %.1f\n", z, (double)z);
    // unsigned 32-bit wrap
    uint32_t u = 0;
    u -= 1;
    printf("u %u\n", u);
    uint32_t s = 12345;
    for (int i = 0; i < 5; ++i) s = lcg(s);
    printf("lcg %u %u\n", s, s >> 16);
    unsigned char c = 250;
    c += 10;
    printf("uchar %d\n", c);
    short sh = 32767;
    sh = sh + 1;  // implementation-defined narrowing (wraps on clang)
    printf("short %d\n", sh);
    printf("bits %d %d %d %d %d\n", 0xF0 & 0x3C, 0xF0 | 0x0F, 0xFF ^ 0x0F, -16 >> 2, 1 << 20);
    printf("bnot %d %u\n", ~5, ~5u);
    // float is single precision, double is double precision
    float f = 0.1f;
    float acc = 0;
    for (int i = 0; i < 10; ++i) acc += f;
    double d = 0;
    for (int i = 0; i < 10; ++i) d += 0.1;
    printf("float %.9g %.17g\n", acc, d);
    printf("conv %d %d %d %d\n", (int)2.9, (int)-2.9, static_cast<int>(7.99f), int(-0.5));
    printf("sqrt %.17g %.9g floor %.1f ceil %.1f\n", std::sqrt(2.0), std::sqrt(2.0f), std::floor(-1.5), std::ceil(-1.5));
    printf("minmax %d %d %d %.2f\n", std::min(3, 9), std::max(3, 9), std::clamp(15, 0, 10), std::max(1.5, -2.0));
    bool b = 5;
    int bi = b + true;
    printf("bool %d %d\n", bi, (int)(3 > 2) + (int)!b);
    // classes, value semantics, references
    Vec2 a(1, 2);
    Vec2 copy = a;
    copy.x = 99;
    Vec2& alias = a;
    alias.y = 50;
    printf("vec %d %d %d %d\n", a.x, a.y, copy.x, copy.y);
    Vec2 sum = a + Vec2(10, 10) * 2;
    sum += Vec2(1, 1);
    printf("ops %d %d %d %d\n", sum.x, sum.y, (int)(sum == Vec2(32, 73)), a.dot(Vec2(2, 3)));
    // polymorphism through references
    Rect r(3, 4);
    Square sq(5);
    Shape& sh1 = r;
    Shape& sh2 = sq;
    printf("virt %d %d %d %d\n", sh1.area(), sh2.area(), sh2.describe(), Shape::created);
    printf("hide %d %d %d\n", r.kind(), sh1.kind(), sq.Rect::area());
    // enums
    Mode m = Mode::Jump;
    Color col = Blue;
    printf("enum %d %d %d\n", (int)m, col, (int)Mode::Run + Green);
    // containers
    std::vector<int> v = {4, 5, 6};
    v.push_back(10);
    v[0] = 1;
    printf("vector %d %d %d %d\n", (int)v.size(), sum_vec(v), v.back(), (int)v.empty());
    v.pop_back();
    v.resize(5);
    printf("resize %d %d %d\n", (int)v.size(), v[4], sum_vec(v));
    std::vector<Vec2> pts;
    grow(pts, 4);
    Vec2 p2 = pts[2];
    pts[2].x = 77;
    for (Vec2& p : pts) p.y += 100;
    int tot = 0;
    for (const Vec2& p : pts) tot += p.x + p.y;
    printf("vec2s %d %d %d %d\n", p2.x, pts[2].x, pts[3].y, tot);
    std::array<int, 5> arr{};
    arr[1] = 3;
    arr.at(4) = 9;
    int carr[6] = {1, 2, 3};
    int grid[3][4] = {{1, 2}, {3}};
    grid[2][3] = 8;
    printf("arrays %d %d %d %d %d %d\n", (int)arr.size(), arr[1] + arr[4], carr[2] + carr[5], grid[0][1], grid[1][0], grid[2][3]);
    std::vector<Vec2> other = pts;
    other[0].x = -1;
    pts = other;
    other[1].x = -2;
    printf("copies %d %d %d\n", pts[0].x, pts[1].x, other[1].x);
    // control flow
    int acc2 = 0;
    for (int i = 0; i < 20; ++i) {
        if (i % 3 == 0) continue;
        if (i > 14) break;
        acc2 += i;
    }
    int k = 0;
    do { k += 3; if (k == 6) continue; } while (k < 10);
    int w = 100;
    while (w > 1) w /= 3;
    printf("flow %d %d %d\n", acc2, k, w);
    printf("switch %d %d %d %d %d\n", classify(8), classify(9), classify(-7), classify(6), classify(3));
    printf("tmpl %d %.2f\n", clamp3(12, 0, 10), clamp3(-0.5, 0.0, 1.0));
    int64_t big = 1;
    for (int i = 0; i < 40; ++i) big *= 2;
    printf("i64 %lld\n", big);
    char ch = 'A' + 2;
    printf("char %c %d\n", ch, ch);
    return 0;
}
