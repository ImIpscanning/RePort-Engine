--!strict
-- Host glue for Test B (hand-written adaptation layer; game logic lives in the generated Game module).
-- Source units: millimetres, Y up -> Roblox studs (1 stud = 0.28 m), axes kept (both right-handed, Y up).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local Players = game:GetService("Players")

local Runtime = ReplicatedStorage:WaitForChild("RePortRuntime")
local GameLoop = require(Runtime:WaitForChild("GameLoop")) :: any
local Input = require(Runtime:WaitForChild("Input")) :: any
local Renderer3D = require(Runtime:WaitForChild("Renderer3D")) :: any
local Camera3D = require(Runtime:WaitForChild("Camera3D")) :: any
local UI = require(Runtime:WaitForChild("UI")) :: any
local Game = require(ReplicatedStorage:WaitForChild("Game")) :: any

local S = 1 / (1000 * 0.28) -- studs per source unit (mm)
local function v(x: number, y: number, z: number): Vector3 return Vector3.new(x * S, y * S, z * S) end

local renderer = Renderer3D.new()
local colors = { Color3.fromRGB(90, 140, 80), Color3.fromRGB(170, 120, 80), Color3.fromRGB(150, 100, 70), Color3.fromRGB(120, 120, 130) }
for i = 0, 3 do
	local lo, hi = v(Game.box(i, 0), Game.box(i, 1), Game.box(i, 2)), v(Game.box(i, 3), Game.box(i, 4), Game.box(i, 5))
	renderer.add(100 + i, { size = hi - lo, color = colors[i + 1] })
	renderer.place(100 + i, CFrame.new((lo + hi) / 2))
end
local coinAt = { v(3000, 1300, 0), v(6000, 2300, 0), v(0, 300, 4000) }
for i, p in coinAt do
	renderer.add(200 + i, { size = Vector3.new(0.8, 0.8, 0.2), color = Color3.fromRGB(255, 210, 60) })
	renderer.place(200 + i, CFrame.new(p))
end
renderer.add(1, { size = v(600, 1800, 600), color = Color3.fromRGB(230, 80, 60) })
local camera = Camera3D.new({ distance = 30, pitch = math.rad(-20), smoothing = 0.2 })
local hud = UI.new(Players.LocalPlayer:WaitForChild("PlayerGui"))

local map = { left = { Enum.KeyCode.A, Enum.KeyCode.Left }, right = { Enum.KeyCode.D, Enum.KeyCode.Right },
	fwd = { Enum.KeyCode.W, Enum.KeyCode.Up }, back = { Enum.KeyCode.S, Enum.KeyCode.Down }, jump = { Enum.KeyCode.Space } }
local isDown = Input.keyReader(UserInputService)
local n = function(b: boolean): number return if b then 1 else 0 end

GameLoop.run(GameLoop.new(60), function()
	local a = Input.resolve(map, isDown)
	-- camera looks toward -Z, so "forward" on screen is -Z in game space
	Game.step(n(a.right) - n(a.left), n(a.back) - n(a.fwd), n(a.jump))
end, function()
	local feet = v(Game.get_x(), Game.get_y(), Game.get_z())
	local center = feet + Vector3.new(0, 1800 * S / 2, 0)
	renderer.place(1, CFrame.new(center))
	camera.update(center)
	hud.setText(`COINS {Game.get_coins()}/3`)
end)
