--!strict
-- Host glue for the C# Gem Courier (hand-written adaptation layer; game logic is the generated Game module).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local Players = game:GetService("Players")

local Runtime = ReplicatedStorage:WaitForChild("RePortRuntime")
local GameLoop = require(Runtime:WaitForChild("GameLoop")) :: any
local Renderer2D = require(Runtime:WaitForChild("Renderer2D")) :: any
local Game = require(ReplicatedStorage:WaitForChild("Game")) :: any
local cfg = require(ReplicatedStorage:WaitForChild("GameConfig")) :: any

local S = 4
local scale = S / cfg.units_per_tile
local renderer = Renderer2D.new({
	studsPerTile = S,
	unitsPerTile = cfg.units_per_tile,
	levelTiles = cfg.level_tiles,
	boxUnits = cfg.player_box_units,
}, Game.SolidAt)

-- gems, patrols and sparks are pooled markers moved every frame from the game state (game units -> studs, studY = -gameY)
local COLORS = { Color3.fromRGB(80, 230, 255), Color3.fromRGB(150, 60, 200), Color3.fromRGB(255, 120, 40) }
local SIZES = { 64, 128, 48 } -- Gem, Patrol, Spark boxes in game units (Game.cs constructors)
local markers: { Part } = {}
local function sync()
	local n = Game.EntityCount()
	for i = #markers + 1, n do
		markers[i] = renderer.addMarker(0, 0, COLORS[1])
	end
	for i, m in markers do
		if i <= n then
			local kind = Game.EntityKind(i - 1) + 1
			local size = SIZES[kind] * scale
			m.Color = COLORS[kind]
			m.Transparency = 0
			m.Position = Vector3.new(Game.EntityX(i - 1) * scale + size / 2, -(Game.EntityY(i - 1) * scale + size / 2), 0)
		else
			m.Transparency = 1
		end
	end
end

local gui = Instance.new("ScreenGui")
gui.Name = "HUD"
gui.ResetOnSpawn = false
local label = Instance.new("TextLabel")
label.Size = UDim2.fromOffset(640, 40)
label.Position = UDim2.fromOffset(12, 12)
label.BackgroundTransparency = 1
label.Font = Enum.Font.Arcade
label.TextSize = 24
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
	Game.Step(down(Enum.KeyCode.A, Enum.KeyCode.Left), down(Enum.KeyCode.D, Enum.KeyCode.Right),
		down(Enum.KeyCode.Space, Enum.KeyCode.W, Enum.KeyCode.Up))
end, function()
	renderer.draw(Game.GetX(), Game.GetY())
	sync()
	label.Text = Game.GetHud()
end)
