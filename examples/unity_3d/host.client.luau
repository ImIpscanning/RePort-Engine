--!strict
-- Host glue for the Unity 3D example (hand-written adaptation layer). Game logic and scene objects live in the
-- generated Game module (report/unity.py): the host only feeds Step(left, right, action) and reads state.
-- Axes: Unity is Y-up left-handed, Roblox Y-up right-handed -> robloxZ = -unityZ (mirror, host only); metres -> studs
-- via runtime/3d Coords. Mesh primitives are placeholders sized from the built-in mesh (Plane 10x10 m, Cube 1 m) x scale.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local Players = game:GetService("Players")

local Runtime = ReplicatedStorage:WaitForChild("RePortRuntime")
local GameLoop = require(Runtime:WaitForChild("GameLoop")) :: any
local Renderer3D = require(Runtime:WaitForChild("Renderer3D")) :: any
local Camera3D = require(Runtime:WaitForChild("Camera3D")) :: any
local Coords = require(Runtime:WaitForChild("Coords")) :: any
local UI = require(Runtime:WaitForChild("UI")) :: any
local GameModule = ReplicatedStorage:WaitForChild("Game")
local Game = require(GameModule) :: any
-- R restarts: the generated module keeps all game state in its upvalues and has no reset entry point,
-- so a restart loads a fresh copy of it (the module requires nothing else)
local function restart() Game = require(GameModule:Clone()) :: any end
game:GetService("UserInputService").InputBegan:Connect(function(io, processed)
	if not processed and io.KeyCode == Enum.KeyCode.R then restart() end
end)

local s = Coords.metresToStuds(1)
-- shortcut: mesh kinds/colours keyed by GameObject name from Assets/Scenes/Arena.unity, upgrade when the adapter exports renderers
local looks = {
	Ground = { size = Vector3.new(10, 0.1, 10), color = Color3.fromRGB(90, 140, 90) },
	Player = { size = Vector3.one, color = Color3.fromRGB(230, 80, 60) },
	Platform = { size = Vector3.one, color = Color3.fromRGB(80, 120, 220) },
	Crate = { size = Vector3.one, color = Color3.fromRGB(170, 120, 60) },
}
-- colours from the project's own materials (report/unity.py looks() -> GameConfig.looks) override the defaults above
for name, l in (require(ReplicatedStorage:WaitForChild("GameConfig")) :: any).looks or {} do
	if looks[name] then looks[name].color = Color3.fromRGB(l.color[1], l.color[2], l.color[3]) end
end
local renderer = Renderer3D.new()
local objs: { [number]: any } = {}
for i = 0, Game.ObjCount() - 1 do
	local go = Game.Obj(i)
	local look = looks[go.name]
	if look then
		local sc = go.transform.localScale
		local inst = renderer.add(i, { size = Vector3.new(look.size.X * sc.x, look.size.Y * sc.y, look.size.Z * sc.z) * s, color = look.color })
		inst.Name = `Placeholder_{go.name}`
		objs[i] = { part = inst :: BasePart }
	end
end

local cam = Camera3D.new({ distance = 14 * s, pitch = math.rad(-40), smoothing = 0.2 })
local hud = UI.new(Players.LocalPlayer:WaitForChild("PlayerGui"))
local function down(...: Enum.KeyCode): number
	for _, k in { ... } do
		if UserInputService:IsKeyDown(k) then return 1 end
	end
	return 0
end
local function studs(p: any): Vector3
	return Vector3.new(p.x, p.y, -p.z) * s
end

GameLoop.run(GameLoop.new(60), function()
	-- input[2] is Unity's Vertical axis (forward, +Z) as well as Jump, see report/unity.py controls
	Game.Step(down(Enum.KeyCode.A, Enum.KeyCode.Left), down(Enum.KeyCode.D, Enum.KeyCode.Right),
		down(Enum.KeyCode.Space, Enum.KeyCode.W, Enum.KeyCode.Up))
end, function()
	for i, o in objs do
		local go = Game.Obj(i) -- by index: R swaps in a fresh module with new objects
		renderer.place(i, CFrame.new(studs(go.transform:get_position())))
		o.part.Transparency = if go:get_activeInHierarchy() then 0 else 1
	end
	cam.update(Vector3.new(Game.Probe_px(), 0, -Game.Probe_pz()) * s)
	hud.setText(`DIST {string.format("%.1f", Game.Probe_dist())}  TOUCHES {Game.Probe_touches()}  BOOSTS {Game.Probe_boosts()}`)
end)
