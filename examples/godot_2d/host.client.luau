--!strict
-- Host glue for the Godot 2D example (hand-written adaptation layer). Game logic, scene tree and scene data are the
-- generated Game module (report/godot.py + report/gdfront.py). The game stays 2D: one XY plane, fixed side camera,
-- Godot pixels -> studs with studY = -gameY (Godot 2D y grows downward).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local Players = game:GetService("Players")

local Runtime = ReplicatedStorage:WaitForChild("RePortRuntime")
local GameLoop = require(Runtime:WaitForChild("GameLoop")) :: any
local Input = require(Runtime:WaitForChild("Input")) :: any
local Renderer2D = require(Runtime:WaitForChild("Renderer2D")) :: any
local UI = require(Runtime:WaitForChild("UI")) :: any
local GameModule = ReplicatedStorage:WaitForChild("Game")
local Game = require(GameModule) :: any
-- R restarts: the generated module keeps all game state in its upvalues and has no reset entry point,
-- so a restart loads a fresh copy of it (the module requires nothing else)
local function restart() Game = require(GameModule:Clone()) :: any end
game:GetService("UserInputService").InputBegan:Connect(function(io, processed)
	if not processed and io.KeyCode == Enum.KeyCode.R then restart() end
end)

local PX_PER_TILE, STUDS_PER_TILE = 16, 2
local k = STUDS_PER_TILE / PX_PER_TILE

local nodes = Game.scene.nodes
local player, label = 0, 0
for i, d in nodes do
	if d.name == "Player" and d.parent == 1 then player = i end
	if d.visual and d.visual.kind == "label" then label = i end
end
local body = { -6, -16, 6, 0 }
for _, d in nodes do
	if d.parent == player and d.visual and d.visual.kind == "rect" then body = d.visual.rect end
end

-- the player box comes from its Body polygon; every other rect visual (Polygon2D/ColorRect) becomes a flat part
local renderer = Renderer2D.new({
	studsPerTile = STUDS_PER_TILE,
	unitsPerTile = PX_PER_TILE,
	levelTiles = { 0, 0 },
	boxUnits = { body[3] - body[1], body[4] - body[2] },
}, function(_x: number, _y: number): number return 0 end)
local parts: { [number]: { part: Part, rect: { number } } } = {}
for i, d in nodes do
	local v = d.visual
	if v and v.kind == "rect" and d.parent ~= player then
		local c = v.color
		local p = renderer.addMarker(0, 0, Color3.new(c[1], c[2], c[3]))
		p.Size = Vector3.new(math.max((v.rect[3] - v.rect[1]) * k, 0.05), math.max((v.rect[4] - v.rect[2]) * k, 0.05), STUDS_PER_TILE / 2)
		parts[i] = { part = p, rect = v.rect }
	end
end

local hud = UI.new(Players.LocalPlayer:WaitForChild("PlayerGui"))
local map = { ui_left = { Enum.KeyCode.A, Enum.KeyCode.Left }, ui_right = { Enum.KeyCode.D, Enum.KeyCode.Right },
	ui_accept = { Enum.KeyCode.Space, Enum.KeyCode.W, Enum.KeyCode.Up } }
local isDown = Input.keyReader(UserInputService)

GameLoop.run(GameLoop.new(Game.scene.fps), function()
	for action, down in Input.resolve(map, isDown) do Game.set_action(action, down) end
	Game.frame()
end, function()
	local p = Game.global_position(player)
	renderer.draw(p.x + body[1], p.y + body[2])
	for i, e in parts do
		local alive = Game.alive(i) and Game.nodes[i].visible
		e.part.Transparency = if alive then 0 else 1
		if alive then
			local g = Game.global_position(i)
			local cx, cy = g.x + (e.rect[1] + e.rect[3]) / 2, g.y + (e.rect[2] + e.rect[4]) / 2
			e.part.Position = Vector3.new(cx * k, -cy * k, 0)
		end
	end
	if label > 0 then hud.setText(Game.nodes[label].text) end
end)
