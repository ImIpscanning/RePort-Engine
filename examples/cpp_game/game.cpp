// Gem Courier: original example game for the RePort C++ frontend (CC0-1.0, RePort Engine project).
// Deterministic: one call to step(left, right, jump) per 60 Hz frame. Units: 1 tile = 128 units.
#include <algorithm>
#include <array>
#include <cstdint>
#include <vector>

// ---- small math library -------------------------------------------------------------------------------------------
namespace mathx {

struct Vec2 {
    int x = 0;
    int y = 0;
    Vec2() {}
    Vec2(int x_, int y_) : x(x_), y(y_) {}
    Vec2 operator+(const Vec2& o) const { return Vec2(x + o.x, y + o.y); }
    Vec2 operator-(const Vec2& o) const { return Vec2(x - o.x, y - o.y); }
    Vec2& operator+=(const Vec2& o) {
        x += o.x;
        y += o.y;
        return *this;
    }
};

// floor division (C++ `/` truncates toward zero; tile lookups need floor for negative coordinates)
int floordiv(int a, int b) {
    int q = a / b;
    if (a % b != 0 && ((a < 0) != (b < 0))) q -= 1;
    return q;
}

template <typename T>
T approach(T value, T target, T step) {
    if (value < target) return std::min(value + step, target);
    if (value > target) return std::max(value - step, target);
    return value;
}

template <typename T>
T sign(T v) {
    return v > 0 ? 1 : (v < 0 ? -1 : 0);
}

}  // namespace mathx

using mathx::Vec2;

// ---- level ----------------------------------------------------------------------------------------------------------
const int TILE = 128;
const int W = 24;
const int H = 14;
// 0 empty, 1 rock, 2 gem, 3 bat, 4 crawler, 5 exit, 6 spikes
const int LEVEL[H][W] = {
    {1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1},
    {1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1},
    {1, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 1},
    {1, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 3, 0, 0, 0, 0, 1, 1, 1, 0, 1},
    {1, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1},
    {1, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 1},
    {1, 0, 0, 0, 0, 0, 0, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 1},
    {1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 1, 1, 1},
    {1, 0, 0, 0, 0, 0, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1},
    {1, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1},
    {1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 1},
    {1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 4, 0, 0, 0, 0, 0, 0, 0, 4, 0, 0, 5, 1},
    {1, 1, 1, 1, 1, 1, 1, 0, 0, 1, 1, 1, 1, 1, 1, 1, 6, 6, 1, 1, 1, 1, 1, 1},
    {1, 1, 1, 1, 1, 1, 1, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1},
};

int tile_at(int tx, int ty) {
    if (tx < 0 || tx >= W || ty < 0) return 1;  // side walls and ceiling are solid
    if (ty >= H) return 0;                      // below the map: open (falling out kills)
    return LEVEL[ty][tx];
}

bool solid(int tx, int ty) {
    int t = tile_at(tx, ty);
    return t == 1 || t == 6;
}

bool box_hits(int x, int y, int w, int h) {
    int x0 = mathx::floordiv(x, TILE), x1 = mathx::floordiv(x + w - 1, TILE);
    int y0 = mathx::floordiv(y, TILE), y1 = mathx::floordiv(y + h - 1, TILE);
    for (int ty = y0; ty <= y1; ++ty)
        for (int tx = x0; tx <= x1; ++tx)
            if (solid(tx, ty)) return true;
    return false;
}

// ---- tuning ---------------------------------------------------------------------------------------------------------
const int GRAVITY = 6;
const int MAX_FALL = 96;
const int JUMP = 88;
const int RUN = 28;
const int ACCEL = 4;
const int JUMP_CUT = 24;

enum class State { Title, Playing, Dying, Won, GameOver };
enum class Kind { Gem, Bat, Crawler };

// ---- entity system --------------------------------------------------------------------------------------------------
struct World;

struct Entity {
    Vec2 pos;
    Vec2 size;
    bool alive = true;
    Entity() {}
    Entity(int tx, int ty, int w, int h) : pos(tx * TILE + (TILE - w) / 2, ty * TILE + (TILE - h)), size(w, h) {}
    virtual ~Entity() = default;
    virtual Kind kind() const = 0;
    virtual void update(World& w) {}
    virtual int points() const { return 10; }
};

struct Gem : Entity {
    Gem(int tx, int ty) : Entity(tx, ty, 64, 64) {}
    Kind kind() const override { return Kind::Gem; }
};

struct Bat : Entity {
    int home = 0;
    int dir = 1;
    int phase = 0;
    int speed = 6;
    Bat(int tx, int ty, int phase_) : Entity(tx, ty, 96, 64), home(tx * TILE), phase(phase_) {}
    Kind kind() const override { return Kind::Bat; }
    void update(World& w) override;
    int points() const override { return 25; }
};

struct Crawler : Entity {
    int dir = -1;
    int speed = 8;
    Crawler(int tx, int ty, int speed_) : Entity(tx, ty, 112, 64), speed(speed_) {}
    Kind kind() const override { return Kind::Crawler; }
    void update(World& w) override;
    int points() const override { return 40; }
};

struct Player {
    Vec2 pos;
    Vec2 vel;
    Vec2 size = Vec2(96, 112);
    bool grounded = false;
    bool jump_held = false;
    int jumps = 0;
    int combo = 0;
};

template <typename E>
void tick_all(World& w, std::vector<E>& list);

const std::array<int, 16> BOB = {0, 6, 11, 15, 16, 15, 11, 6, 0, -6, -11, -15, -16, -15, -11, -6};

struct World {
    Player player;
    std::vector<Gem> gems;
    std::vector<Bat> bats;
    std::vector<Crawler> crawlers;
    State state = State::Title;
    int score = 0;
    int lives = 3;
    int frame = 0;
    int timer = 0;
    int loops = 0;
    int dist = 0;
    uint32_t seed = 2463534242u;
    float cam = 0;
    bool start_held = true;

    World() { build(); }

    int rand15() {
        seed = seed * 1103515245u + 12345u;  // unsigned: wraps modulo 2^32 by definition
        return static_cast<int>((seed >> 16) & 0x7FFFu);
    }

    void build() {
        gems.clear();
        bats.clear();
        crawlers.clear();
        for (int ty = 0; ty < H; ++ty) {
            for (int tx = 0; tx < W; ++tx) {
                switch (LEVEL[ty][tx]) {
                    case 2: gems.push_back(Gem(tx, ty)); break;
                    case 3: bats.push_back(Bat(tx, ty, rand15() % 16)); break;
                    case 4: crawlers.push_back(Crawler(tx, ty, 6 + rand15() % 5 + loops)); break;
                    default: break;
                }
            }
        }
        spawn();
    }

    void spawn() {
        player = Player();
        player.pos = Vec2(2 * TILE + 16, 11 * TILE + 16);
    }

    int gems_left() const {
        int n = 0;
        for (const Gem& g : gems)
            if (g.alive) ++n;
        return n;
    }

    int enemies_alive() const {
        int n = 0;
        for (const Bat& b : bats) n += b.alive ? 1 : 0;
        for (const Crawler& c : crawlers) n += c.alive ? 1 : 0;
        return n;
    }

    void hurt() {
        state = State::Dying;
        timer = 45;
        player.vel = Vec2(0, -JUMP / 2);
    }

    void touch(Entity& e) {
        Player& p = player;
        switch (e.kind()) {
            case Kind::Gem:
                e.alive = false;
                score += e.points() + p.combo * 5;
                break;
            case Kind::Bat:
            case Kind::Crawler:
                if (p.vel.y > 0 && p.pos.y + p.size.y - e.pos.y < 48) {
                    e.alive = false;
                    p.combo += 1;
                    score += e.points() * p.combo;
                    p.vel.y = -JUMP * 2 / 3;
                } else {
                    hurt();
                }
                break;
        }
    }

    void move_player(int left, int right, int jump) {
        Player& p = player;
        int dir = right - left;
        p.vel.x = mathx::approach(p.vel.x, dir * RUN, ACCEL);
        if (jump && !p.jump_held && p.grounded) {
            p.vel.y = -JUMP;
            p.grounded = false;
            p.jumps++;
        }
        if (!jump && p.vel.y < -JUMP_CUT) p.vel.y = -JUMP_CUT;
        p.jump_held = jump != 0;
        p.vel.y = std::min(p.vel.y + GRAVITY, MAX_FALL);

        p.pos.x += p.vel.x;
        if (p.vel.x != 0 && box_hits(p.pos.x, p.pos.y, p.size.x, p.size.y)) {
            if (p.vel.x > 0) p.pos.x = mathx::floordiv(p.pos.x + p.size.x - 1, TILE) * TILE - p.size.x;
            else p.pos.x = (mathx::floordiv(p.pos.x, TILE) + 1) * TILE;
            p.vel.x = 0;
        }
        dist += p.vel.x < 0 ? -p.vel.x : p.vel.x;

        p.pos.y += p.vel.y;
        p.grounded = false;
        if (box_hits(p.pos.x, p.pos.y, p.size.x, p.size.y)) {
            if (p.vel.y > 0) {
                p.pos.y = mathx::floordiv(p.pos.y + p.size.y - 1, TILE) * TILE - p.size.y;
                p.grounded = true;
                p.combo = 0;
            } else {
                p.pos.y = (mathx::floordiv(p.pos.y, TILE) + 1) * TILE;
            }
            p.vel.y = 0;
        }
        if (p.grounded) {
            int fy = mathx::floordiv(p.pos.y + p.size.y, TILE);
            if (tile_at(mathx::floordiv(p.pos.x, TILE), fy) == 6 || tile_at(mathx::floordiv(p.pos.x + p.size.x - 1, TILE), fy) == 6) hurt();
        }
        if (p.pos.y > H * TILE) hurt();
    }

    void play(int left, int right, int jump) {
        move_player(left, right, jump);
        if (state != State::Playing) return;
        tick_all(*this, bats);
        tick_all(*this, crawlers);
        tick_all(*this, gems);
        int ex = mathx::floordiv(player.pos.x + player.size.x / 2, TILE);
        int ey = mathx::floordiv(player.pos.y + player.size.y / 2, TILE);
        if (state == State::Playing && tile_at(ex, ey) == 5) {
            state = State::Won;
            timer = 60;
            score += 100 * lives + 50 * (static_cast<int>(gems.size()) - gems_left());
        }
    }

    void step(int left, int right, int jump) {
        frame++;
        bool pressed = jump != 0 && !start_held;
        start_held = jump != 0;
        switch (state) {
            case State::Title:
                if (pressed) state = State::Playing;
                break;
            case State::Playing:
                play(left, right, jump);
                break;
            case State::Dying:
                player.vel.y = std::min(player.vel.y + GRAVITY, MAX_FALL);
                player.pos.y += player.vel.y;
                timer--;
                if (timer <= 0) {
                    lives--;
                    if (lives <= 0) {
                        state = State::GameOver;
                    } else {
                        spawn();
                        state = State::Playing;
                    }
                }
                break;
            case State::Won:
                timer--;
                if (timer == 0) {
                    loops++;
                    build();
                    state = State::Playing;
                }
                break;
            case State::GameOver:
                if (pressed) restart();
                break;
        }
        int target = player.pos.x - 8 * TILE;
        cam = cam + (static_cast<float>(target) - cam) * 0.125f;
    }

    void restart();
};

template <typename E>
void tick_all(World& w, std::vector<E>& list) {
    for (E& e : list) {
        if (!e.alive) continue;
        Entity& base = e;  // dispatch through the base class: virtual update/kind/points
        base.update(w);
        const Player& p = w.player;
        bool hit = p.pos.x < base.pos.x + base.size.x && base.pos.x < p.pos.x + p.size.x &&
                   p.pos.y < base.pos.y + base.size.y && base.pos.y < p.pos.y + p.size.y;
        if (hit && w.state == State::Playing) w.touch(base);
    }
}

void World::restart() {
    World fresh;
    *this = fresh;  // value assignment: every member is copied
    state = State::Playing;
}

void Bat::update(World& w) {
    phase = (phase + 1) % 64;
    pos.x += dir * (speed + w.loops);
    if (pos.x > home + 3 * TILE || pos.x < home - 3 * TILE || box_hits(pos.x, pos.y, size.x, size.y)) {
        dir = -dir;
        pos.x += dir * (speed + w.loops) * 2;
    }
    pos.y += BOB[phase / 4] / 4;
}

void Crawler::update(World& w) {
    int nx = pos.x + dir * speed;
    int ahead = dir > 0 ? nx + size.x : nx - 1;
    int below = mathx::floordiv(pos.y + size.y, TILE);
    if (box_hits(nx, pos.y, size.x, size.y) || !solid(mathx::floordiv(ahead, TILE), below)) {
        dir = -dir;
        return;
    }
    pos.x = nx;
}

World world;

// ---- entry points -----------------------------------------------------------------------------------------------------
void step(int left, int right, int jump) { world.step(left, right, jump); }

int get_x() { return world.player.pos.x; }
int get_y() { return world.player.pos.y; }
int get_vy() { return world.player.vel.y; }
int get_score() { return world.score; }
int get_lives() { return world.lives; }
int get_state() { return static_cast<int>(world.state); }
int get_frame() { return world.frame; }
int get_gems() { return world.gems_left(); }
int get_enemies() { return world.enemies_alive(); }
int get_cam() { return static_cast<int>(world.cam); }
int get_rng() { return static_cast<int>(world.seed % 100000u); }
int get_dist() { return world.dist; }
int get_jumps() { return world.player.jumps; }
int get_loops() { return world.loops; }
int get_foes() {  // checksum of enemy positions
    int sum = 0;
    for (const Bat& b : world.bats) sum += b.pos.x * 3 + b.pos.y;
    for (const Crawler& c : world.crawlers) sum += c.pos.x * 5 + c.pos.y;
    return sum;
}

// host helpers (rendering only; not traced)
int solid_at(int tx, int ty) { return solid(tx, ty) ? 1 : 0; }
int tile_kind(int tx, int ty) { return tile_at(tx, ty); }
int gem_count() { return static_cast<int>(world.gems.size()); }
int gem_alive(int i) { return world.gems[i].alive ? 1 : 0; }
int gem_x(int i) { return world.gems[i].pos.x; }
int gem_y(int i) { return world.gems[i].pos.y; }
int enemy_count() { return static_cast<int>(world.bats.size() + world.crawlers.size()); }
int enemy_alive(int i) {
    int nb = static_cast<int>(world.bats.size());
    return (i < nb ? world.bats[i].alive : world.crawlers[i - nb].alive) ? 1 : 0;
}
int enemy_x(int i) {
    int nb = static_cast<int>(world.bats.size());
    return i < nb ? world.bats[i].pos.x : world.crawlers[i - nb].pos.x;
}
int enemy_y(int i) {
    int nb = static_cast<int>(world.bats.size());
    return i < nb ? world.bats[i].pos.y : world.crawlers[i - nb].pos.y;
}
