--!strict
-- Host glue for Test A (hand-written adaptation layer; game logic lives in the generated Game module).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local Players = game:GetService("Players")

local Runtime = ReplicatedStorage:WaitForChild("RePortRuntime")
local GameLoop = require(Runtime:WaitForChild("GameLoop")) :: any
local Renderer2D = require(Runtime:WaitForChild("Renderer2D")) :: any
local Game = require(ReplicatedStorage:WaitForChild("Game")) :: any
local cfg = require(ReplicatedStorage:WaitForChild("GameConfig")) :: any

local renderer = Renderer2D.new({
	studsPerTile = 4,
	unitsPerTile = cfg.units_per_tile,
	levelTiles = cfg.level_tiles,
	boxUnits = cfg.player_box_units,
}, Game.solid)
local gem = renderer.addMarker(8, 8, Color3.fromRGB(80, 200, 255))

local gui = Instance.new("ScreenGui")
gui.Name = "HUD"
gui.ResetOnSpawn = false
local label = Instance.new("TextLabel")
label.Size = UDim2.fromOffset(240, 40)
label.Position = UDim2.fromOffset(12, 12)
label.BackgroundTransparency = 1
label.Font = Enum.Font.Arcade
label.TextSize = 28
label.TextXAlignment = Enum.TextXAlignment.Left
label.TextColor3 = Color3.new(1, 1, 1)
label.Parent = gui
gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")

local function down(...: Enum.KeyCode): number
	for _, k in { ... } do
		if UserInputService:IsKeyDown(k) then
			return 1
		end
	end
	return 0
end

local loop = GameLoop.new(60)
GameLoop.run(loop, function()
	Game.step(down(Enum.KeyCode.A, Enum.KeyCode.Left), down(Enum.KeyCode.D, Enum.KeyCode.Right),
		down(Enum.KeyCode.Space, Enum.KeyCode.W, Enum.KeyCode.Up))
end, function()
	renderer.draw(Game.get_x(), Game.get_y())
	gem.Transparency = if Game.get_gem() ~= 0 then 1 else 0
	label.Text = `SCORE {Game.get_score()}`
end)
