--!strict
-- Host glue for CaseA2-TilesExe (hand-written ADAPTATION layer, not reconstructed code).
-- Game logic, level, graphics tables and the software framebuffer all come from the reconstructed Game module;
-- this script only feeds keyboard input at the reference's fixed 60 Hz and copies the 128x96 framebuffer to an
-- EditableImage. Colour decoding assumes 0x00RRGGBB: the binary does not establish the channel order (UNRESOLVED,
-- see reconstructed/RECONSTRUCTION.md), so on-screen colours are an adaptation, while framebuffer indices are traced.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local AssetService = game:GetService("AssetService")
local Players = game:GetService("Players")

local Runtime = ReplicatedStorage:WaitForChild("RePortRuntime")
local GameLoop = require(Runtime:WaitForChild("GameLoop")) :: any
local Game = require(ReplicatedStorage:WaitForChild("Game")) :: any

local W, H, SCALE = 128, 96, 6
local img = AssetService:CreateEditableImage({ Size = Vector2.new(W, H) })
local pixels = buffer.create(W * H * 4)

local gui = Instance.new("ScreenGui")
gui.Name = "TilesScreen"
gui.ResetOnSpawn = false
gui.IgnoreGuiInset = true
local screen = Instance.new("ImageLabel")
screen.Name = "Framebuffer"
screen.Size = UDim2.fromOffset(W * SCALE, H * SCALE)
screen.AnchorPoint = Vector2.new(0.5, 0.5)
screen.Position = UDim2.fromScale(0.5, 0.5)
screen.BackgroundColor3 = Color3.new(0, 0, 0)
screen.ResampleMode = Enum.ResamplerMode.Pixelated
screen.ImageContent = Content.fromObject(img)
screen.Parent = gui
local label = Instance.new("TextLabel")
label.Size = UDim2.fromOffset(300, 40)
label.Position = UDim2.fromOffset(12, 12)
label.BackgroundTransparency = 1
label.Font = Enum.Font.Arcade
label.TextSize = 28
label.TextXAlignment = Enum.TextXAlignment.Left
label.TextColor3 = Color3.new(1, 1, 1)
label.Parent = gui
gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")

-- palette entries 0..7 (count inferred from the table layout, see RECONSTRUCTION.md)
local rgb: { { number } } = {}
for i = 0, 7 do
	local c = Game.get_color(i)
	rgb[i + 1] = { (c // 65536) % 256, (c // 256) % 256, c % 256 }
end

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
	Game.game_step(down(Enum.KeyCode.A, Enum.KeyCode.Left), down(Enum.KeyCode.D, Enum.KeyCode.Right),
		down(Enum.KeyCode.Space, Enum.KeyCode.W, Enum.KeyCode.Up))
end, function()
	Game.render()
	for i = 0, W * H - 1 do
		local c = rgb[Game.get_pixel(i) + 1]
		buffer.writeu8(pixels, i * 4, c[1])
		buffer.writeu8(pixels, i * 4 + 1, c[2])
		buffer.writeu8(pixels, i * 4 + 2, c[3])
		buffer.writeu8(pixels, i * 4 + 3, 255)
	end
	img:WritePixelsBuffer(Vector2.zero, img.Size, pixels)
	label.Text = `SCORE {Game.get_score()}`
end)
