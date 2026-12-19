--!strict
-- Host glue for the Unreal example (hand-written adaptation layer). Game logic lives in the generated Game module
-- (report/unreal.py): the host only feeds Step(left, right, action) and reads ActorX/Y/Z and Probe_* getters.
-- Axes: Unreal is Z-up LEFT-handed in centimetres (X forward, Y right). Converted here only: metres = cm / 100, and
-- Y is negated before runtime/3d Coords.zUpMetresToRobloxStuds (which expects Z-up right-handed), so robloxZ = +unrealY.
-- Levels (.umap) are binary and not read: actors come from report.game.json and are drawn as placeholder Parts.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local Players = game:GetService("Players")

local Runtime = ReplicatedStorage:WaitForChild("RePortRuntime")
local GameLoop = require(Runtime:WaitForChild("GameLoop")) :: any
local Renderer3D = require(Runtime:WaitForChild("Renderer3D")) :: any
local Camera3D = require(Runtime:WaitForChild("Camera3D")) :: any
local Coords = require(Runtime:WaitForChild("Coords")) :: any
local UI = require(Runtime:WaitForChild("UI")) :: any
local Game = require(ReplicatedStorage:WaitForChild("Game")) :: any

local function studs(x: number, y: number, z: number): Vector3
	local rx, ry, rz = Coords.zUpMetresToRobloxStuds(x / 100, -y / 100, z / 100)
	return Vector3.new(rx, ry, rz)
end
local s = Coords.metresToStuds(1)

-- actor order matches report.game.json: 0 = Runner (possessed pawn), 1 = Marker. Sizes are placeholders (no meshes read).
local looks = {
	[0] = { name = "Runner", size = Vector3.new(0.8, 1.0, 0.8), color = Color3.fromRGB(230, 80, 60) },
	[1] = { name = "Marker", size = Vector3.new(0.5, 0.5, 0.5), color = Color3.fromRGB(255, 210, 60) },
}
local renderer = Renderer3D.new()
for i = 0, Game.ActorCount() - 1 do
	local look = looks[i] or { name = `Actor{i}`, size = Vector3.one * 0.5, color = Color3.fromRGB(180, 180, 180) }
	renderer.add(i, { size = look.size * s, color = look.color }).Name = `Placeholder_{look.name}`
end
-- visual-only lane floor (not an actor): Runner rests at Z = 50 cm, lanes are |Y| <= 300 cm
local floor = renderer.add(-1, { size = Vector3.new(60, 0.1, 6) * s, color = Color3.fromRGB(90, 90, 100) })
floor.Name = "Placeholder_LaneFloor"

local cam = Camera3D.new({ distance = 8 * s, yaw = math.rad(-90), pitch = math.rad(-20), smoothing = 0.25 })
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
	for i = 0, Game.ActorCount() - 1 do
		renderer.place(i, CFrame.new(studs(Game.ActorX(i), Game.ActorY(i), Game.ActorZ(i))))
	end
	local p = studs(Game.ActorX(0), Game.ActorY(0), Game.ActorZ(0))
	renderer.place(-1, CFrame.new(Vector3.new(p.X, studs(0, 0, 0).Y, 0) - Vector3.new(0, 0.05 * s, 0)))
	cam.update(p)
	hud.setText(`SCORE {Game.Probe_score()}  COINS {Game.Probe_coins()}  COMBO {Game.Probe_combo()}`)
end)
-- No restart: the generated Game module has no reset/restart entry point.
