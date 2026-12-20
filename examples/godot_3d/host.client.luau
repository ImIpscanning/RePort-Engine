--!strict
-- Host glue for the Godot 3D example (hand-written adaptation layer). Game logic, scene tree and scene data are the
-- generated Game module. Godot and Roblox are both Y-up right-handed with -Z forward: axes are kept, metres -> studs
-- (runtime/3d Coords, 1 stud = 0.28 m). Primitive meshes become Parts sized from the scene data.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Runtime = ReplicatedStorage:WaitForChild("RePortRuntime")
local GameLoop = require(Runtime:WaitForChild("GameLoop")) :: any
local Input = require(Runtime:WaitForChild("Input")) :: any
local Renderer3D = require(Runtime:WaitForChild("Renderer3D")) :: any
local Coords = require(Runtime:WaitForChild("Coords")) :: any
local GameModule = ReplicatedStorage:WaitForChild("Game")
local Game = require(GameModule) :: any
-- R restarts: the generated module keeps all game state in its upvalues and has no reset entry point,
-- so a restart loads a fresh copy of it (the module requires nothing else)
local function restart() Game = require(GameModule:Clone()) :: any end
game:GetService("UserInputService").InputBegan:Connect(function(io, processed)
	if not processed and io.KeyCode == Enum.KeyCode.R then restart() end
end)

local s = Coords.metresToStuds(1)
local function basisCFrame(p: Vector3, b: { number }?): CFrame
	if not b then return CFrame.new(p) end
	-- Godot writes Transform3D basis row-major (basis.rows), the same order CFrame.new takes
	return CFrame.new(p.X, p.Y, p.Z, b[1], b[2], b[3], b[4], b[5], b[6], b[7], b[8], b[9])
end

local renderer = Renderer3D.new()
local meshes: { [number]: { basis: { number }? } } = {}
local camera = 0
for i, d in Game.scene.nodes do
	local v = d.visual
	if v and v.kind == "mesh" then
		local c = v.color
		renderer.add(i, { size = Vector3.new(v.size[1], v.size[2], v.size[3]) * s, color = Color3.new(c[1], c[2], c[3]) })
		meshes[i] = { basis = v.basis }
	elseif v and v.kind == "camera3d" then
		camera = i
	end
end
if camera > 0 then
	local cam = workspace.CurrentCamera
	cam.CameraType = Enum.CameraType.Scriptable
	cam.FieldOfView = Game.scene.nodes[camera].visual.fov
end

local map = { ui_left = { Enum.KeyCode.A, Enum.KeyCode.Left }, ui_right = { Enum.KeyCode.D, Enum.KeyCode.Right },
	ui_accept = { Enum.KeyCode.Space, Enum.KeyCode.W, Enum.KeyCode.Up } }
local isDown = Input.keyReader(UserInputService)
local function studs(i: number): Vector3
	local g = Game.global_position(i)
	return Vector3.new(g.x, g.y, g.z) * s
end

GameLoop.run(GameLoop.new(Game.scene.fps), function()
	for action, down in Input.resolve(map, isDown) do Game.set_action(action, down) end
	Game.frame()
end, function()
	for i, m in meshes do renderer.place(i, basisCFrame(studs(i), m.basis)) end
	if camera > 0 then workspace.CurrentCamera.CFrame = basisCFrame(studs(camera), Game.scene.nodes[camera].visual.basis) end
end)
