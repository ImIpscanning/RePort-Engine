--!strict
-- Host glue for the external tic-tac-toe module (hand-written adaptation layer, written by RePort's operator; the
-- game rules come from the unmodified upstream tictactoe.lua converted to the Game module).
-- Keys 1-9 place the current player's mark (numpad layout: 7 8 9 top row), R resets. Crosses start.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local Players = game:GetService("Players")
local Game = require(ReplicatedStorage:WaitForChild("Game")) :: any

local cells: { [number]: { [number]: Part } } = {}
for x = 1, 3 do
	cells[x] = {}
	for y = 1, 3 do
		local p = Instance.new("Part")
		p.Anchored = true; p.CanCollide = false
		p.Size = Vector3.new(3.6, 3.6, 0.4)
		p.Position = Vector3.new((x - 2) * 4, (2 - y) * 4, 0) -- x = column, y = row (row 1 at the top)
		p.Parent = workspace
		cells[x][y] = p
	end
end
local cam = workspace.CurrentCamera
cam.CameraType = Enum.CameraType.Scriptable
cam.CFrame = CFrame.lookAt(Vector3.new(0, 0, 22), Vector3.zero)

local gui = Instance.new("ScreenGui"); gui.ResetOnSpawn = false
local label = Instance.new("TextLabel")
label.Size = UDim2.new(1, 0, 0, 48); label.BackgroundTransparency = 1
label.TextColor3 = Color3.new(1, 1, 1); label.TextStrokeTransparency = 0; label.TextScaled = true
label.Font = Enum.Font.Arcade; label.Parent = gui
gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")

local COLORS = { [0] = Color3.fromRGB(60, 64, 80), [1] = Color3.fromRGB(230, 70, 60), [2] = Color3.fromRGB(70, 140, 235) }
local NAMES = { [1] = "X", [2] = "O" }
local turn = 1

local function draw()
	for x = 1, 3 do for y = 1, 3 do cells[x][y].Color = COLORS[Game.get(y, x)] end end
	local won, who = Game.has_winner()
	if won then label.Text = NAMES[who] .. " WINS - R TO RESET"
	elseif Game.is_complete() then label.Text = "DRAW - R TO RESET"
	else label.Text = "TURN " .. NAMES[turn] .. "  KEYS 1-9" end
end

-- key -> (row, column) in numpad layout; the module indexes board[row][column]
local KEYS = { [Enum.KeyCode.Seven] = {1, 1}, [Enum.KeyCode.Eight] = {1, 2}, [Enum.KeyCode.Nine] = {1, 3},
	[Enum.KeyCode.Four] = {2, 1}, [Enum.KeyCode.Five] = {2, 2}, [Enum.KeyCode.Six] = {2, 3},
	[Enum.KeyCode.One] = {3, 1}, [Enum.KeyCode.Two] = {3, 2}, [Enum.KeyCode.Three] = {3, 3} }

UserInputService.InputBegan:Connect(function(io, processed)
	if processed then return end
	if io.KeyCode == Enum.KeyCode.R then Game.reset(); turn = 1; draw(); return end
	local rc = KEYS[io.KeyCode]
	if not rc or Game.has_winner() or Game.is_complete() then return end
	if Game.get(rc[1], rc[2]) ~= 0 then return end -- occupied: the module itself does not check
	Game.set(rc[1], rc[2], turn)
	turn = 3 - turn
	draw()
end)
draw()
