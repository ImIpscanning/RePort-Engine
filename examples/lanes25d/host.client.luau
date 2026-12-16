--!strict
-- Host glue for the 2.5D lane test (hand-written adaptation layer; logic lives in the generated Game module).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local Players = game:GetService("Players")

local Runtime = ReplicatedStorage:WaitForChild("RePortRuntime")
local GameLoop = require(Runtime:WaitForChild("GameLoop")) :: any
local Input = require(Runtime:WaitForChild("Input")) :: any
local Plane25D = require(Runtime:WaitForChild("Plane25D")) :: any
local Renderer25D = require(Runtime:WaitForChild("Renderer25D")) :: any
local UI = require(Runtime:WaitForChild("UI")) :: any
local Game = require(ReplicatedStorage:WaitForChild("Game")) :: any
local cfg = require(ReplicatedStorage:WaitForChild("GameConfig")) :: any

local U = cfg.units_per_tile
local T = 4 -- studs per tile
local plane = Plane25D.new({ lanes = { 0, -8, -16 }, studsPerUnit = T / U, yDown = true }) -- lane 1 = front
local r = Renderer25D.new(plane, { distance = 70, height = 6, fieldOfView = 40 })
local laneColor = { Color3.fromRGB(110, 90, 70), Color3.fromRGB(90, 110, 70), Color3.fromRGB(70, 90, 120) }

for ln = 0, cfg.lanes - 1 do
	for ty = 0, 15 do
		for tx = 0, 47 do
			if Game.solid(tx, ty, ln) ~= 0 then
				-- tile centre in game units (y down); place() maps it onto lane ln+1
				r.place(r.addPart(`Tile_{ln}_{tx}_{ty}`, Vector3.new(T, T, T), laneColor[ln + 1]), (tx + 0.5) * U, (ty + 0.5) * U, ln + 1)
			end
		end
	end
end
local star = r.addPart("Star", Vector3.new(2, 2, 2), Color3.fromRGB(255, 220, 60))
r.place(star, 2048, 2176, 3)
local player = r.addPart("Player", Vector3.new(192 * T / U, 224 * T / U, 3), Color3.fromRGB(230, 80, 60))
local hud = UI.new(Players.LocalPlayer:WaitForChild("PlayerGui"))

local map = { left = { Enum.KeyCode.A, Enum.KeyCode.Left }, right = { Enum.KeyCode.D, Enum.KeyCode.Right },
	back = { Enum.KeyCode.W, Enum.KeyCode.Up }, front = { Enum.KeyCode.S, Enum.KeyCode.Down }, jump = { Enum.KeyCode.Space } }
local isDown = Input.keyReader(UserInputService)
local n = function(b: boolean): number return if b then 1 else 0 end
local depth: number? = nil

GameLoop.run(GameLoop.new(60), function()
	local a = Input.resolve(map, isDown)
	Game.step(n(a.right) - n(a.left), n(a.back) - n(a.front), n(a.jump))
end, function()
	local x, y, lane = Game.get_x() + 96, Game.get_y() + 112, Game.get_lane() + 1
	local _, _, laneDepth = plane:toWorld(0, 0, lane)
	depth = plane:approachDepth(depth or laneDepth, lane, 1) -- visual only; simulation lane switch is instant
	r.place(player, x, y, lane, depth)
	r.focus(x, y, 2)
	star.Transparency = if Game.get_score() > 0 then 1 else 0
	hud.setText(`SCORE {Game.get_score()}  LANE {lane}`)
end)
