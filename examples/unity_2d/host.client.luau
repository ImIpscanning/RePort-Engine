--!strict
-- Host glue for the Unity 2D example (hand-written adaptation layer). Game logic and scene objects live in the
-- generated Game module (report/unity.py): the host only feeds Step(left, right, action) and reads state.
-- The game stays 2D: one XY plane, fixed side camera, 1 Unity unit = 2 studs, Unity 2D is y-up so studY = unityY.
-- Sprites are not imported: every GameObject is a coloured placeholder Part sized from its localScale (sprite m_Size 1x1).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local Players = game:GetService("Players")

local Runtime = ReplicatedStorage:WaitForChild("RePortRuntime")
local GameLoop = require(Runtime:WaitForChild("GameLoop")) :: any
local Renderer2D = require(Runtime:WaitForChild("Renderer2D")) :: any
local UI = require(Runtime:WaitForChild("UI")) :: any
local Game = require(ReplicatedStorage:WaitForChild("Game")) :: any

local S = 2 -- studs per Unity unit
local renderer = Renderer2D.new({ studsPerTile = S, unitsPerTile = 1, levelTiles = { 0, 0 }, boxUnits = { 1, 1 } },
	function(_x: number, _y: number): number return 0 end)

local player
local parts: { [any]: Part } = {}
for i = 0, Game.ObjCount() - 1 do
	local go = Game.Obj(i)
	if go.name == "Player" then
		player = go
	elseif go.name ~= "Main Camera" then
		local color = if go.name == "Ground" then Color3.fromRGB(92, 64, 51)
			elseif string.find(go.name, "Gem") then Color3.fromRGB(255, 210, 60) else Color3.fromRGB(180, 180, 180)
		local p = renderer.addMarker(0, 0, color)
		p.Name = `Placeholder_{go.name}`
		local sc = go.transform.localScale
		p.Size = Vector3.new(math.max(sc.x, 0.05) * S, math.max(sc.y, 0.05) * S, S / 2)
		parts[go] = p
	end
end
assert(player, "unity_2d host: scene has no GameObject named Player")

local hud = UI.new(Players.LocalPlayer:WaitForChild("PlayerGui"))
local function down(...: Enum.KeyCode): number
	for _, k in { ... } do
		if UserInputService:IsKeyDown(k) then return 1 end
	end
	return 0
end

GameLoop.run(GameLoop.new(60), function()
	Game.Step(down(Enum.KeyCode.A, Enum.KeyCode.Left), down(Enum.KeyCode.D, Enum.KeyCode.Right),
		down(Enum.KeyCode.Space, Enum.KeyCode.W, Enum.KeyCode.Up))
end, function()
	-- Renderer2D.draw takes the box top-left in y-down units (also moves the fixed side camera)
	renderer.draw(Game.Probe_px() - 0.5, -Game.Probe_py() - 0.5)
	for go, p in parts do
		local alive = go:get_activeInHierarchy()
		p.Transparency = if alive then 0 else 1
		if alive then
			local pos = go.transform:get_position()
			p.Position = Vector3.new(pos.x * S, pos.y * S, 0)
		end
	end
	hud.setText(`SCORE {Game.Probe_score()}  GEMS {Game.Probe_pickups()}  JUMPS {Game.Probe_jumps()}`)
end)
-- No restart: the generated Game module has no reset/restart entry point.
