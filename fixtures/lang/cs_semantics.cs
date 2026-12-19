// C# semantics fixture (V5 §8): run under .NET and as generated Luau; the printed lines must be identical.
// Original code, CC0. Each block exercises one semantic decision documented in docs/subsets/csharp.md.
using System;
using System.Collections.Generic;
using System.Linq;

namespace Sem
{
    enum Mode { Off, Slow = 3, Fast }

    interface IShape { double Area(); string Label { get; } }

    struct Vec { public int X; public int Y; public Vec(int x, int y) { X = x; Y = y; }
        public void Move(int dx) { X += dx; }
        public static Vec operator +(Vec a, Vec b) => new Vec(a.X + b.X, a.Y + b.Y);
        public override string ToString() => $"({X},{Y})"; }

    struct Box { public Vec Min; public int Tag; }

    abstract class Shape : IShape
    {
        static int created;
        public static int Created => created;
        protected Shape() { created++; }
        public abstract double Area();
        public virtual string Label => "shape";
        public string Describe() => Label + ":" + Area().ToString("F2");
    }

    class Rect : Shape
    {
        public int W { get; set; }
        public int H { get; private set; }
        public Rect(int w, int h) { W = w; H = h; }
        public Rect(int side) : this(side, side) { }
        public override double Area() => W * H;
        public override string Label => "rect" + W + "x" + H;
    }

    class Circle : Shape
    {
        readonly float r;
        public Circle(float r) { this.r = r; }
        public override double Area() => Math.PI * r * r;
        public override string Label => "circle";
    }

    class Counter<T>
    {
        readonly List<T> items = new List<T>();
        public int Count => items.Count;
        public void Add(T item) { items.Add(item); }
        public T Get(int i) => items[i];
    }

    class Bus
    {
        public event Action<string> Message;
        public Func<int, int> Transform;
        public void Send(string s) { Message?.Invoke(s); }
    }

    class Item { public string Name; public int Key; public Item(string n, int k) { Name = n; Key = k; } }

    static class Program
    {
        static int calls;
        static readonly int[] primes = { 2, 3, 5, 7, 11 };
        static int Twice(int x) { calls++; return x * 2; }
        static int Add(int a, int b = 10) => a + b;

        public static void Main()
        {
            // 32-bit integer semantics (unchecked wraparound, truncating division, remainder sign)
            int big = int.MaxValue; big++; Console.WriteLine(big);
            int m = 123456789; Console.WriteLine(m * 1000); Console.WriteLine(-m * 77777);
            int neg = -7; Console.WriteLine(neg / 2); Console.WriteLine(neg % 3); Console.WriteLine(7 / -2);
            Console.WriteLine(neg >> 1); Console.WriteLine(1 << 35); Console.WriteLine(~neg); Console.WriteLine(neg & 0xFF ^ 3 | 16);
            uint u = 0; u--; Console.WriteLine(u); Console.WriteLine(u >> 4);
            byte b = 250; b += 10; Console.WriteLine(b);
            short sh = short.MaxValue; sh++; Console.WriteLine(sh);
            char c = 'A'; c++; Console.WriteLine(c); Console.WriteLine(c + 1); Console.WriteLine((char)(c + 1));
            long l = 3000000000L * 2; Console.WriteLine(l);
            // casts: truncation toward zero; .NET 9+ saturates float->int, small types wrap after int32 saturation
            double d = -3.7, e12 = 1e12, d300 = 300.9, dn = -5.5, d70k = 70000.25;
            Console.WriteLine((int)d); Console.WriteLine((int)e12); Console.WriteLine((byte)d300);
            double nan = 0.0 / 0.0; Console.WriteLine((int)nan); Console.WriteLine((uint)dn); Console.WriteLine((short)d70k);
            int k = 300; Console.WriteLine((byte)k); Console.WriteLine((sbyte)k);
            // float vs double
            float f = 0.1f; Console.WriteLine(f * 3); Console.WriteLine(f * 3.0); Console.WriteLine((double)f);
            float acc = 0; for (int i = 0; i < 10; i++) acc += 0.1f; Console.WriteLine(acc);
            double dacc = 0; for (int i = 0; i < 10; i++) dacc += 0.1; Console.WriteLine(dacc);
            Console.WriteLine(16777217f); Console.WriteLine(1e15); Console.WriteLine(1e17); Console.WriteLine(0.00001); Console.WriteLine(-0.0);
            Console.WriteLine(1.0 / 0); Console.WriteLine(nan); Console.WriteLine(7.5 % 2); Console.WriteLine(-7.5 % 2);
            // Math
            Console.WriteLine(Math.Round(2.5) + " " + Math.Round(3.5) + " " + Math.Round(-2.5) + " " + Math.Floor(-1.5) + " " + Math.Ceiling(1.2));
            Console.WriteLine(Math.Max(3, 9) + " " + Math.Min(-1.5, 2) + " " + Math.Abs(-4) + " " + Math.Clamp(15, 0, 10) + " " + Math.Sign(-2.5));
            Console.WriteLine(Math.Sqrt(2) + " " + Math.Pow(2, 10) + " " + MathF.Sqrt(2f) + " " + Math.Max(nan, 1));
            // strings and formatting
            string s = "Hello, World";
            Console.WriteLine(s.Length + " " + s.Substring(7) + " " + s.Substring(0, 5).ToUpper() + " " + s.IndexOf("World") + " " + s.Contains("lo,"));
            Console.WriteLine(s.Replace("l", "L") + " " + "  pad ".Trim() + "|" + "7".PadLeft(3, '0') + "|" + "x".PadRight(3) + "|");
            Console.WriteLine($"{42,6}|{42,-6}|{3.14159:F3}|{-5:D4}|{255:X}|{255:x4}|{2.5:F0}|{1.0 / 3}");
            Console.WriteLine("" + 1 + 2 + " " + (1 + 2) + " " + true + " " + 'z' + " " + null + " " + Mode.Slow + " " + (Mode)4 + " " + (Mode)9);
            Console.WriteLine(string.Join(",", new List<string> { "a", "b", "c" }) + " " + string.IsNullOrEmpty("") + " " + s.StartsWith("Hell") + s.EndsWith("x"));
            // structs are values
            var v1 = new Vec(1, 2); var v2 = v1; v2.X = 50; v2.Move(5);
            Console.WriteLine(v1 + " " + v2 + " " + (v1 + v2));
            var box = new Box(); box.Min.X = 3; var box2 = box; box2.Min.Y = 9;
            Console.WriteLine(box.Min + " " + box2.Min + " " + box.Tag);
            var vs = new Vec[3]; vs[1].X = 4; Console.WriteLine(vs[0] + " " + vs[1]);
            var vl = new List<Vec> { new Vec(1, 1) }; var copy = vl[0]; copy.X = 99; Console.WriteLine(vl[0]);
            // classes, inheritance, virtual dispatch, interfaces, properties
            var shapes = new List<Shape> { new Rect(2, 3), new Circle(1.5f), new Rect(4) };
            foreach (var sh2 in shapes) Console.WriteLine(sh2.Describe());
            IShape ish = shapes[0]; Console.WriteLine(ish.Label + " " + ish.Area() + " " + Shape.Created + " " + (ish is Rect) + " " + (ish is Circle));
            var r = shapes[2] as Rect; r.W = 10; Console.WriteLine(r.Area() + " " + r.H);
            if (shapes[1] is Circle circ) Console.WriteLine("circle " + circ.Area().ToString("F4"));
            // generics
            var cnt = new Counter<string>(); cnt.Add("x"); cnt.Add("y"); Console.WriteLine(cnt.Count + cnt.Get(1));
            // delegates and events: multicast, removal of the last matching handler, ?.Invoke on null
            var bus = new Bus(); var log = new List<string>();
            Action<string> h1 = m1 => log.Add("1:" + m1);
            Action<string> h2 = m1 => log.Add("2:" + m1);
            bus.Message += h1; bus.Message += h2; bus.Message += h1; bus.Send("a");
            bus.Message -= h1; bus.Send("b"); bus.Message -= h1; bus.Message -= h2; bus.Send("c");
            Console.WriteLine(string.Join(" ", log));
            bus.Transform = Twice; Console.WriteLine(bus.Transform(21) + " " + calls);
            Func<int, int, int> mul = (x, y) => x * y; Console.WriteLine(mul(6, 7) + Add(1) + Add(1, 2));
            int captured = 0; Action inc = () => captured++; inc(); inc(); Console.WriteLine(captured);
            // collections
            var list = new List<int> { 5, 3, 8, 1 };
            list.Insert(1, 9); list.RemoveAt(0); list.Remove(8); list.Add(4); list.Sort();
            Console.WriteLine(string.Join(",", list.ConvertAllToStrings()) + " " + list.Count + " " + list.Contains(4) + " " + list.IndexOf(9));
            Console.WriteLine(list.Any(x => x > 8) + " " + list.All(x => x > 0) + " " + list.Count(x => x % 2 == 1) + " " + list.Sum());
            list.RemoveAll(x => x < 4); Console.WriteLine(list.Count + " " + list[0]);
            var items = new List<Item>();
            for (int i = 0; i < 40; i++) items.Add(new Item("i" + i, (i * 7) % 5));
            items.Sort((x, y) => x.Key.CompareToInt(y.Key));
            var order = new List<string>(); foreach (var it in items) order.Add(it.Name);
            Console.WriteLine(string.Join(",", order));
            var dict = new Dictionary<string, int> { { "one", 1 }, { "two", 2 }, { "three", 3 } };
            dict.Remove("two"); dict["four"] = 4; dict["one"] = 11; dict.Add("five", 5);
            foreach (var kv in dict) Console.Write(kv.Key + "=" + kv.Value + ";");
            Console.WriteLine();
            if (dict.TryGetValue("four", out var four)) Console.WriteLine("four " + four + " " + dict.ContainsKey("two") + " " + dict.Count);
            int total = 0; foreach (var p in primes) total += p; Console.WriteLine(total + " " + primes.Length);
            // control flow
            for (int i = 0; i < 10; i++) { if (i % 3 == 0) continue; if (i > 7) break; Console.Write(i); }
            Console.WriteLine();
            int w = 0; do { w += 3; if (w == 6) continue; Console.Write(w); } while (w < 12);
            Console.WriteLine();
            foreach (var mode in new[] { Mode.Off, Mode.Slow, Mode.Fast })
            {
                switch (mode) { case Mode.Off: Console.Write("off "); break; case Mode.Slow: case Mode.Fast: Console.Write("on "); break; }
            }
            Console.WriteLine(Classify(0) + Classify(5) + Classify(-3));
            int t = 5; int pre = ++t; int post = t++; Console.WriteLine(pre + " " + post + " " + t);
            string maybe = null; Console.WriteLine((maybe ?? "dflt") + " " + (maybe?.Length == null));
            // exceptions
            try { var empty = new List<int>(); Console.WriteLine(empty[3]); }
            catch (Exception e) { Console.WriteLine("caught " + e.Message); }
            try { throw new InvalidOperationException("bad state"); }
            catch (InvalidOperationException e) { Console.WriteLine(e.Message); }
        }

        static string Classify(int x) => x switch { 0 => "zero ", 5 => "five ", _ => "other " };
    }

    static class Ext
    {
        public static List<string> ConvertAllToStrings(this List<int> l) { var o = new List<string>(); foreach (var x in l) o.Add(x.ToString()); return o; }
        public static int CompareToInt(this int a, int b) => a < b ? -1 : a > b ? 1 : 0;
    }
}
