// Gem Courier: a small original side-view game written for RePort Engine's C# frontend (CC0).
// Deterministic: fixed step, integer sub-pixel units (16 per pixel), an own LCG, no clocks or System.Random.
// Host contract: Game.Step(left, right, jump) once per frame; Game.Get* expose the state; SolidAt/GemX/... feed the
// renderer. Structure: a state machine (GameState), entities with virtual Update (Entity -> Player/Gem/Patrol/Spark),
// value-type geometry (Vec2, Box), events (World.Collected/Hurt) wired to a Scoreboard, waves of gems for progression.
using System;
using System.Collections.Generic;

namespace GemCourier
{
    enum GameState { Ready, Playing, Dying, GameOver }

    struct Vec2
    {
        public int X, Y;
        public Vec2(int x, int y) { X = x; Y = y; }
        public static Vec2 operator +(Vec2 a, Vec2 b) => new Vec2(a.X + b.X, a.Y + b.Y);
    }

    struct Box
    {
        public Vec2 Pos;
        public int W, H;
        public Box(Vec2 pos, int w, int h) { Pos = pos; W = w; H = h; }
        public bool Overlaps(Box o) =>
            Pos.X < o.Pos.X + o.W && o.Pos.X < Pos.X + W && Pos.Y < o.Pos.Y + o.H && o.Pos.Y < Pos.Y + H;
    }

    interface IUpdatable { void Update(World world); }

    abstract class Entity : IUpdatable
    {
        public Vec2 Pos;
        public Vec2 Vel;
        public bool Alive = true;
        protected readonly int w, h;
        protected Entity(int x, int y, int w, int h) { Pos = new Vec2(x, y); this.w = w; this.h = h; }
        public Box Bounds => new Box(Pos, w, h);
        public abstract void Update(World world);
        public virtual int Points => 0;
        public virtual bool Harmful => false;
    }

    class Gem : Entity
    {
        int phase;
        public int Value { get; }
        public Gem(int x, int y, int value, int phase) : base(x, y, 64, 64) { Value = value; this.phase = phase; }
        public override void Update(World world)
        {
            phase = (phase + 1) % 32;
            Pos.Y += phase < 16 ? 1 : -1;  // bob up and down
        }
        public override int Points => Value;
    }

    class Patrol : Entity
    {
        readonly int left, right;
        public Patrol(int x, int y, int left, int right, int speed) : base(x, y, World.Tile, World.Tile)
        {
            this.left = left; this.right = right; Vel.X = speed;
        }
        public override void Update(World world)
        {
            Pos.X += Vel.X;
            if (Pos.X < left || Pos.X > right) { Vel.X = -Vel.X; Pos.X += Vel.X; }
        }
        public override bool Harmful => true;
    }

    class Spark : Entity
    {
        public Spark(int x) : base(x, 0, 48, 48) { Vel.Y = 2; }
        public override void Update(World world)
        {
            Vel.Y = Math.Min(Vel.Y + 1, 40);
            Pos.Y += Vel.Y;
            if (world.Solid(Pos.X + 24, Pos.Y + 48) || Pos.Y > World.H * World.Tile) Alive = false;
        }
        public override bool Harmful => true;
    }

    class Player : Entity
    {
        public const int Gravity = 6, JumpSpeed = -110, Speed = 24, MaxFall = 120;
        public bool OnGround;
        public int Jumps;
        public int Distance;
        public Player(int x, int y) : base(x, y, 12 * 16, 14 * 16) { }

        public void Control(int left, int right, int jump)
        {
            Vel.X = (right - left) * Speed;
            if (jump != 0 && OnGround) { Vel.Y = JumpSpeed; OnGround = false; Jumps++; }
        }

        public override void Update(World world)
        {
            Vel.Y = Math.Min(Vel.Y + Gravity, MaxFall);
            int oldX = Pos.X;
            Pos.X += Vel.X;
            if (Vel.X > 0 && world.SolidColumn(Pos.X + w - 1, Pos.Y, Pos.Y + h - 1))
                Pos.X = (Pos.X + w) / World.Tile * World.Tile - w;
            else if (Vel.X < 0 && world.SolidColumn(Pos.X, Pos.Y, Pos.Y + h - 1))
                Pos.X = (Pos.X / World.Tile + 1) * World.Tile;
            Distance += Math.Abs(Pos.X - oldX);
            Pos.Y += Vel.Y;
            OnGround = false;
            if (Vel.Y > 0 && world.SolidRow(Pos.Y + h - 1, Pos.X, Pos.X + w - 1))
            {
                Pos.Y = (Pos.Y + h) / World.Tile * World.Tile - h; Vel.Y = 0; OnGround = true;
            }
            else if (Vel.Y < 0 && world.SolidRow(Pos.Y, Pos.X, Pos.X + w - 1))
            {
                Pos.Y = (Pos.Y / World.Tile + 1) * World.Tile; Vel.Y = 0;
            }
        }
    }

    class World
    {
        public const int Tile = 128, W = 20, H = 12;
        static readonly string[] Level = {
            "....................",
            "....................",
            "......g.......g.....",
            "....#####...#####...",
            "....................",
            "..g.............g...",
            "#####....e...#######",
            "....................",
            ".........g..........",
            "...#############....",
            "....................",
            "################..##",
        };

        public readonly Player Player;
        public readonly List<Entity> Entities = new List<Entity>();
        public event Action<Entity> Collected;
        public event Action Hurt;
        public int Wave { get; private set; }
        uint seed = 12345;

        public World()
        {
            Player = new Player(Tile, 4 * Tile);
            for (int ty = 0; ty < H; ty++)
                for (int tx = 0; tx < W; tx++)
                    if (Level[ty][tx] == 'e') Entities.Add(new Patrol(tx * Tile, ty * Tile, 6 * Tile, 12 * Tile, 8));
            SpawnGems();
        }

        void SpawnGems()  // one gem on every free 'g' spot the player is not standing on
        {
            Wave++;
            int phase = 0;
            for (int ty = 0; ty < H; ty++)
                for (int tx = 0; tx < W; tx++)
                    if (Level[ty][tx] == 'g' && !Entities.Exists(e => e is Gem && e.Pos.X / Tile == tx && e.Pos.Y / Tile == ty)
                        && !Player.Bounds.Overlaps(new Box(new Vec2(tx * Tile, ty * Tile), Tile, Tile)))
                    {
                        Entities.Add(new Gem(tx * Tile + 32, ty * Tile + 32, 10 * Wave, phase));
                        phase += 5;
                    }
        }

        public uint Next() { seed = seed * 1664525u + 1013904223u; return seed; }
        public uint Seed => seed;

        public static bool SolidTile(int tx, int ty)
        {
            if (tx < 0 || tx >= W) return true;
            if (ty < 0 || ty >= H) return false;
            return Level[ty][tx] == '#';
        }

        static int TileOf(int p) => p < 0 ? -1 : p / Tile;
        public bool Solid(int px, int py) => SolidTile(TileOf(px), TileOf(py));
        public bool SolidColumn(int px, int y0, int y1) { for (int ty = TileOf(y0); ty <= TileOf(y1); ty++) if (SolidTile(TileOf(px), ty)) return true; return false; }
        public bool SolidRow(int py, int x0, int x1) { for (int tx = TileOf(x0); tx <= TileOf(x1); tx++) if (SolidTile(tx, TileOf(py))) return true; return false; }

        public int CountGems() { int n = 0; foreach (var e in Entities) if (e is Gem) n++; return n; }
        public int CountHazards() => Entities.Count - CountGems();

        public void Update(bool playing)
        {
            var box = Player.Bounds;
            foreach (IUpdatable u in Entities)
            {
                u.Update(this);
                var e = (Entity)u;
                if (!playing || !e.Alive || !box.Overlaps(e.Bounds)) continue;
                if (e is Gem gem) { gem.Alive = false; Collected?.Invoke(gem); }
                else if (e.Harmful) Hurt?.Invoke();
            }
            Entities.RemoveAll(e => !e.Alive);
            if (CountGems() <= 3) SpawnGems();  // refill the free gem spots away from the player: the next wave is worth more
            if (playing && (Next() >> 16) % 100 < 2) Entities.Add(new Spark((int)(Next() >> 8 & 2047) % (W * Tile - 48)));
        }

        public void ResetPlayer()
        {
            Player.Pos = new Vec2(Tile, 4 * Tile);
            Player.Vel = new Vec2(0, 0);
            Entities.RemoveAll(e => e is Spark);
        }
    }

    class Scoreboard
    {
        public int Score { get; private set; }
        public int Combo { get; private set; }
        int comboTimer;
        public readonly Dictionary<string, int> Stats = new Dictionary<string, int>();

        public void OnCollected(Entity e)
        {
            Combo = comboTimer > 0 ? Combo + 1 : 1;
            comboTimer = 90;
            Score += e.Points * Combo;
            Count("gems");
        }

        public void OnHurt() { Count("hits"); Combo = 0; comboTimer = 0; }

        public void Tick() { if (comboTimer > 0 && --comboTimer == 0) Combo = 0; }

        public int Get(string key) => Stats.TryGetValue(key, out var n) ? n : 0;

        void Count(string key) { Stats.TryGetValue(key, out var n); Stats[key] = n + 1; }
    }

    static class Game
    {
        const int StartLives = 3;
        static World world;
        static Scoreboard board;
        static GameState state;
        static int lives, frame, timer;

        static Game() { Reset(); }

        static void Reset()
        {
            world = new World();
            board = new Scoreboard();
            world.Collected += board.OnCollected;
            world.Hurt += OnHurt;
            state = GameState.Ready;
            lives = StartLives;
            timer = 0;
        }

        static void OnHurt()
        {
            if (state != GameState.Playing) return;
            board.OnHurt();
            lives--;
            state = GameState.Dying;
            timer = 30;
        }

        public static void Step(int left, int right, int jump)
        {
            frame++;
            switch (state)
            {
                case GameState.Ready:
                    world.Update(false);
                    if (left + right + jump > 0) state = GameState.Playing;
                    break;
                case GameState.Playing:
                    world.Player.Control(left, right, jump);
                    world.Player.Update(world);
                    world.Update(true);
                    board.Tick();
                    if (world.Player.Pos.Y > World.H * World.Tile) OnHurt();
                    break;
                case GameState.Dying:
                    world.Update(false);
                    if (--timer > 0) break;
                    if (lives == 0)
                    {
                        state = GameState.GameOver;
                        timer = 60;
                        world.Collected -= board.OnCollected;
                    }
                    else
                    {
                        world.ResetPlayer();
                        state = GameState.Playing;
                    }
                    break;
                default:
                    timer--;
                    if (timer <= 0 && jump != 0) Reset();
                    break;
            }
        }

        public static int GetX() => world.Player.Pos.X;
        public static int GetY() => world.Player.Pos.Y;
        public static int GetVy() => world.Player.Vel.Y;
        public static int GetScore() => board.Score;
        public static int GetCombo() => board.Combo;
        public static int GetLives() => lives;
        public static int GetState() => (int)state;
        public static int GetFrame() => frame;
        public static int GetWave() => world.Wave;
        public static int GetGems() => world.CountGems();
        public static int GetHazards() => world.CountHazards();
        public static int GetGround() => world.Player.OnGround ? 1 : 0;
        public static int GetJumps() => world.Player.Jumps;
        public static int GetDist() => world.Player.Distance;
        public static int GetHits() => board.Get("hits");
        public static double GetSeedFrac() => world.Seed / 4294967296.0;
        public static string GetHud() => $"SCORE {board.Score:D6}  x{board.Combo}  LIVES {lives}  WAVE {world.Wave}  {state}";
        public static int GetHudLen() => GetHud().Length;

        // renderer feed (host.client.luau)
        public static bool SolidAt(int tx, int ty) => World.SolidTile(tx, ty);
        public static int EntityCount() => world.Entities.Count;
        public static int EntityX(int i) => world.Entities[i].Pos.X;
        public static int EntityY(int i) => world.Entities[i].Pos.Y;
        public static int EntityKind(int i) => world.Entities[i] is Gem ? 0 : world.Entities[i] is Patrol ? 1 : 2;
    }
}
