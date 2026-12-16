#include <stdio.h>
/* Original fixture for RePort Engine (CC0). */
int clamp(int x, int lo, int hi) {
    if (x < lo) return lo;
    else if (x > hi) return hi;
    return x;
}
int idiv_test(int a, int b) { return a / b; }
int imod_test(int a, int b) { return a % b; }
int to_int(float f) { return f; }
int is_zero(int x) { return !x; }
int sum_to(int n) {
    int s = 0;
    for (int i = 1; i <= n; i++) { s += i; }
    return s;
}
int gcd(int a, int b) {
    while (b) { int t = b; b = a % b; a = t; }
    return a;
}
int fact(int n) { if (n <= 1) return 1; return n * fact(n - 1); }
float lerp(float a, float b, float t) { return a + (b - a) * t; }
int sign_bits(int x) { return (x > 0) - (x < 0); }
