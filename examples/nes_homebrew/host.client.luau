--!strict
-- Host glue for Ember Run (hand-written adaptation layer). Game logic: the generated Game module (game.c).
-- Graphics: tiles and the BG/sprite palettes the NES adapter read out of the ROM (GameConfig.gfx); 2C02 colour indices
-- are shown with RePort's display colours (gfx.palette, 64 entries). 256x240 at 60 steps/s, drawn by runtime
-- TileScreen.composePal into an EditableImage. No emulator.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local AssetService = game:GetService("AssetService")
local Players = game:GetService("Players")

local Runtime = ReplicatedStorage:WaitForChild("RePortRuntime")
local GameLoop = require(Runtime:WaitForChild("GameLoop")) :: any
local TileScreen = require(Runtime:WaitForChild("TileScreen")) :: any
local Game = require(ReplicatedStorage:WaitForChild("Game")) :: any
local cfg = require(ReplicatedStorage:WaitForChild("GameConfig")) :: any

local W, H, SCALE = cfg.screen[1], cfg.screen[2], cfg.screen_scale
local tiles: { { number } } = cfg.gfx.tiles
local palette: { { number } } = cfg.gfx.palette
local bgPal: { number } = cfg.gfx.palettes.bg
local sprPal: { number } = cfg.gfx.palettes.sprites
local img = AssetService:CreateEditableImage({ Size = Vector2.new(W, H) })
local shades = buffer.create(W * H)
local pixels = buffer.create(W * H * 4)

local gui = Instance.new("ScreenGui")
gui.Name = "NesScreen"
gui.ResetOnSpawn = false
gui.IgnoreGuiInset = true
local screen = Instance.new("ImageLabel")
screen.Name = "Framebuffer"
-- fit the viewport (keeping the aspect ratio), never larger than the configured integer scale
screen.Size = UDim2.fromScale(1, 1)
local aspect = Instance.new("UIAspectRatioConstraint")
aspect.AspectRatio = W / H
aspect.Parent = screen
local cap = Instance.new("UISizeConstraint")
cap.MaxSize = Vector2.new(W * SCALE, H * SCALE)
cap.Parent = screen
screen.AnchorPoint = Vector2.new(0.5, 0.5)
screen.Position = UDim2.fromScale(0.5, 0.5)
screen.BackgroundColor3 = Color3.new(0, 0, 0)
screen.ResampleMode = Enum.ResamplerMode.Pixelated
screen.ImageContent = Content.fromObject(img)
screen.Parent = gui
gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
pcall(function() -- the chat window would cover the game screen
	game:GetService("StarterGui"):SetCoreGuiEnabled(Enum.CoreGuiType.Chat, false)
end)

local function down(...: Enum.KeyCode): number
	for _, k in { ... } do
		if UserInputService:IsKeyDown(k) then
			return 1
		end
	end
	return 0
end

local function sprites(): { any }
	local list = {}
	for i = 0, 1 do
		if Game.spr_on(i) ~= 0 then
			table.insert(list, { x = Game.spr_x(i), y = Game.spr_y(i), tile = Game.spr_tile(i), index = i,
				pal = Game.spr_pal(i), flip = Game.spr_flip(i) ~= 0 })
		end
	end
	return list
end

local loop = GameLoop.new(60)
GameLoop.run(loop, function()
	-- NES pad on the keyboard: arrows/A-D move, Space/Z = A (jump), Enter = Start
	Game.step(down(Enum.KeyCode.A, Enum.KeyCode.Left), down(Enum.KeyCode.D, Enum.KeyCode.Right),
		down(Enum.KeyCode.Space, Enum.KeyCode.Z, Enum.KeyCode.W, Enum.KeyCode.Up), down(Enum.KeyCode.Return))
end, function()
	TileScreen.composePal(shades, W, H, tiles, Game.bg_at, Game.pal_at, bgPal, sprites(), sprPal)
	for i = 0, W * H - 1 do
		local c = palette[buffer.readu8(shades, i) + 1]
		buffer.writeu8(pixels, i * 4, c[1])
		buffer.writeu8(pixels, i * 4 + 1, c[2])
		buffer.writeu8(pixels, i * 4 + 2, c[3])
		buffer.writeu8(pixels, i * 4 + 3, 255)
	end
	img:WritePixelsBuffer(Vector2.zero, img.Size, pixels)
end)
