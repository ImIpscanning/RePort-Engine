-- Orbit Keeper: a small original top-down arena game written in Lua 5.4 for RePort Engine's Lua frontend (CC0).
-- Deterministic: fixed step, integer units (16 per pixel), own LCG, no os/io.
-- Controls: left/right rotate the ship, jump = thrust. Collect orbs, avoid drones; 3 lives.
-- Host contract: M.step(left, right, jump) once per frame; M.get_* accessors.
local M = {}

local UNIT = 16
local ARENA_W, ARENA_H = 160 * UNIT, 120 * UNIT
local TILE = 8 * UNIT
local DIRS = 16
-- integer direction table (sin/cos * 64), filled once so both sides use the same numbers
local DX, DY = {}, {}
for i = 0, DIRS - 1 do
  local a = i * 2 * math.pi / DIRS
  DX[i] = math.floor(math.cos(a) * 64 + 0.5)
  DY[i] = math.floor(math.sin(a) * 64 + 0.5)
end

-- ---------- tiny class helper (metatables) ----------
local function class(parent)
  local c = {}
  c.__index = c
  if parent then setmetatable(c, { __index = parent }) end
  c.new = function(...)
    local o = setmetatable({}, c)
    o:init(...)
    return o
  end
  return c
end

local Entity = class()
function Entity:init(x, y, r) self.x, self.y, self.r, self.alive = x, y, r, true end
function Entity:hits(o)
  local dx, dy, rr = self.x - o.x, self.y - o.y, self.r + o.r
  return dx * dx + dy * dy < rr * rr
end

local Ship = class(Entity)
function Ship:init(x, y)
  Entity.init(self, x, y, 5 * UNIT)
  self.dir, self.vx, self.vy, self.cool = 12, 0, 0, 0
end
function Ship:update(left, right, thrust)
  if self.cool > 0 then self.cool = self.cool - 1
  elseif left == 1 then self.dir = (self.dir - 1) % DIRS; self.cool = 3
  elseif right == 1 then self.dir = (self.dir + 1) % DIRS; self.cool = 3 end
  if thrust == 1 then
    self.vx = self.vx + DX[self.dir] // 8
    self.vy = self.vy + DY[self.dir] // 8
  end
  -- drag: keep 15/16 of the speed, rounding toward zero like the integer reference would
  self.vx = self.vx - (self.vx >= 0 and self.vx // 16 or -((-self.vx) // 16))
  self.vy = self.vy - (self.vy >= 0 and self.vy // 16 or -((-self.vy) // 16))
  self.x = math.max(TILE + self.r, math.min(ARENA_W - TILE - self.r, self.x + self.vx))
  self.y = math.max(TILE + self.r, math.min(ARENA_H - TILE - self.r, self.y + self.vy))
end

local Drone = class(Entity)
function Drone:init(x, y, vx, vy)
  Entity.init(self, x, y, 4 * UNIT)
  self.vx, self.vy = vx, vy
end
function Drone:update()
  self.x, self.y = self.x + self.vx, self.y + self.vy
  if self.x < TILE + self.r or self.x > ARENA_W - TILE - self.r then self.vx = -self.vx end
  if self.y < TILE + self.r or self.y > ARENA_H - TILE - self.r then self.vy = -self.vy end
end

-- ---------- world state ----------
local W

local function lcg_maker(seed)
  local s = seed
  return function(n)  -- closure over its own seed; products stay below 2^53
    s = (s * 75 + 74) % 65537
    return s % n
  end
end

-- generic-for iterator over live entities (skips dead ones without rebuilding the table)
local function alive(list)
  local i = 0
  return function()
    repeat i = i + 1 until list[i] == nil or list[i].alive
    return list[i]
  end
end

local function compact(list)
  local j = 0
  for i = 1, #list do
    if list[i].alive then j = j + 1; list[j] = list[i] end
  end
  for i = #list, j + 1, -1 do list[i] = nil end
end

-- spawner as a coroutine: yields how many frames to wait, spawns between waits
local function spawner()
  return coroutine.wrap(function()
    local wave = 0
    while true do
      wave = wave + 1
      for _ = 1, 2 + wave % 3 do
        local x = TILE * 2 + W.rand(ARENA_W - TILE * 4)
        local y = TILE * 2 + W.rand(ARENA_H - TILE * 4)
        W.orbs[#W.orbs + 1] = Entity.new(x, y, 3 * UNIT)
      end
      if wave % 2 == 0 and #W.drones < 4 then
        local d = W.rand(DIRS)
        W.drones[#W.drones + 1] = Drone.new(TILE * 2, TILE * 2 + W.rand(ARENA_H // 2), DX[d] // 4 + 1, DY[d] // 4 + 1)
      end
      coroutine.yield(90 + W.rand(60))
    end
  end)
end

-- ---------- state machine: each state is a table of closures ----------
local states = {}
local function go(name) W.state = name; W.timer = 0; if states[name].enter then states[name].enter() end end

states.menu = {
  update = function(l, r, j) if j == 1 and W.timer > 10 then go("play") end end,
}
states.play = {
  enter = function() W.wait = 0 end,
  update = function(l, r, j)
    W.ship:update(l, r, j)
    if W.wait <= 0 then W.wait = W.spawn() else W.wait = W.wait - 1 end
    for o in alive(W.orbs) do
      if o:hits(W.ship) then o.alive = false; W.score = W.score + 10 + W.combo; W.combo = math.min(W.combo + 1, 9) end
    end
    for d in alive(W.drones) do
      d:update()
      if d:hits(W.ship) then
        d.alive = false; W.lives = W.lives - 1; W.combo = 0
        if W.lives <= 0 then go("over") return end
      end
    end
    compact(W.orbs); compact(W.drones)
  end,
}
states.over = {
  update = function(l, r, j) if W.timer > 60 and j == 1 then M.reset() end end,
}

function M.reset()
  W = { orbs = {}, drones = {}, score = 0, lives = 3, combo = 0, frame = 0, timer = 0, rand = lcg_maker(4242) }
  W.ship = Ship.new(ARENA_W // 2, ARENA_H // 2)
  W.spawn = spawner()
  go("menu")
end

function M.step(left, right, jump)
  states[W.state].update(left, right, jump)
  W.timer = W.timer + 1
  W.frame = W.frame + 1
end

local STATE_ID = { menu = 0, play = 1, over = 2 }
function M.get_x() return W.ship.x end
function M.get_y() return W.ship.y end
function M.get_vx() return W.ship.vx end
function M.get_vy() return W.ship.vy end
function M.get_dir() return W.ship.dir end
function M.get_score() return W.score end
function M.get_lives() return W.lives end
function M.get_state() return STATE_ID[W.state] end
function M.get_orbs() return #W.orbs end
function M.get_drones() return #W.drones end
function M.get_frame() return W.frame end
function M.get_combo() return W.combo end
-- render accessors for the host (0-based indices)
function M.orb_x(i) return W.orbs[i + 1].x end
function M.orb_y(i) return W.orbs[i + 1].y end
function M.drone_x(i) return W.drones[i + 1].x end
function M.drone_y(i) return W.drones[i + 1].y end
function M.solid(tx, ty)
  return (tx == 0 or ty == 0 or tx == ARENA_W // TILE - 1 or ty == ARENA_H // TILE - 1) and 1 or 0
end
function M.hud()
  return string.format("SCORE %5d  LIVES %d  x%d  %s", W.score, W.lives, W.combo,
    W.state == "menu" and "PRESS SPACE" or (W.state == "over" and "GAME OVER" or ""))
end

function M.get_hud_len() return #M.hud() end
function M.get_wall() return M.solid(0, 5) + M.solid(3, 3) end

M.reset()
return M
