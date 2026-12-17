--!strict
-- Host glue for the Lua Orbit Keeper (hand-written adaptation layer; game logic is the generated Game module).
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
}, Game.solid)

-- coins and enemies are pooled markers moved every frame from the game state (game units -> studs, studY = -gameY)
local coinMarkers, enemyMarkers = {}, {}
for i = 1, 12 do
	coinMarkers[i] = renderer.addMarker(0, 0, Color3.fromRGB(255, 210, 60))
end
for i = 1, 4 do
	enemyMarkers[i] = renderer.addMarker(0, 0, Color3.fromRGB(150, 60, 200))
end
local function place(markers: { Part }, count: number, getX: (number) -> number, getY: (number) -> number, size: number)
	for i, m in markers do
		if i <= count then
			m.Transparency = 0
			m.Position = Vector3.new(getX(i - 1) * scale + size / 2, -(getY(i - 1) * scale + size / 2), 0)
		else
			m.Transparency = 1
		end
	end
end

local gui = Instance.new("ScreenGui")
gui.Name = "HUD"
gui.ResetOnSpawn = false
local label = Instance.new("TextLabel")
label.Size = UDim2.fromOffset(520, 40)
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
	Game.step(down(Enum.KeyCode.A, Enum.KeyCode.Left), down(Enum.KeyCode.D, Enum.KeyCode.Right),
		down(Enum.KeyCode.Space, Enum.KeyCode.W, Enum.KeyCode.Up))
end, function()
	renderer.draw(Game.get_x() - 80, Game.get_y() - 80) -- ship centre -> top-left of its 160-unit box
	-- orbs radius 48 units, drones radius 64 units; positions are centres
	place(coinMarkers, Game.get_orbs(), function(i) return Game.orb_x(i) - 48 end, function(i) return Game.orb_y(i) - 48 end, 96 * scale)
	place(enemyMarkers, Game.get_drones(), function(i) return Game.drone_x(i) - 64 end, function(i) return Game.drone_y(i) - 64 end, 128 * scale)
	label.Text = Game.hud()
end)
