--!strict
-- Host glue for Gem Courier (hand-written adaptation layer; the game logic is the generated Game module from game.cpp).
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
}, Game.solid_at)

-- gems and enemies are pooled markers moved every frame from the game state (game units -> studs, studY = -gameY)
local gemMarkers, enemyMarkers = {}, {}
for i = 1, Game.gem_count() do
	gemMarkers[i] = renderer.addMarker(0, 0, Color3.fromRGB(80, 220, 255))
end
for i = 1, Game.enemy_count() do
	enemyMarkers[i] = renderer.addMarker(0, 0, Color3.fromRGB(150, 60, 200))
end
local function place(markers: { Part }, alive: (number) -> number, getX: (number) -> number, getY: (number) -> number, size: number)
	for i, m in markers do
		if alive(i - 1) == 1 then
			m.Transparency = 0
			m.Position = Vector3.new(getX(i - 1) * scale + size / 2, -(getY(i - 1) * scale + size / 2), 0)
		else
			m.Transparency = 1
		end
	end
end

local STATES = { [0] = "PRESS JUMP", [1] = "", [2] = "OUCH", [3] = "EXIT REACHED", [4] = "GAME OVER - PRESS JUMP" }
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
	Game.step(down(Enum.KeyCode.A, Enum.KeyCode.Left), down(Enum.KeyCode.D, Enum.KeyCode.Right),
		down(Enum.KeyCode.Space, Enum.KeyCode.W, Enum.KeyCode.Up))
end, function()
	renderer.draw(Game.get_x(), Game.get_y())
	place(gemMarkers, Game.gem_alive, Game.gem_x, Game.gem_y, 64 * scale)
	place(enemyMarkers, Game.enemy_alive, Game.enemy_x, Game.enemy_y, 96 * scale)
	label.Text = string.format("SCORE %d  LIVES %d  GEMS %d  %s", Game.get_score(), Game.get_lives(), Game.get_gems(),
		STATES[Game.get_state()] or "")
end)
