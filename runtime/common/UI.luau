--!strict
-- RePort runtime/common (Roblox-bound): minimal HUD text and a full-screen fade for scene transitions.
local TweenService = game:GetService("TweenService")

local UI = {}

function UI.new(playerGui: Instance)
	local gui = Instance.new("ScreenGui")
	gui.Name = "RePortHUD"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true

	local label = Instance.new("TextLabel")
	label.Name = "HUDText"
	label.Size = UDim2.fromOffset(320, 40)
	label.Position = UDim2.fromOffset(12, 48)
	label.BackgroundTransparency = 1
	label.Font = Enum.Font.Arcade
	label.TextSize = 28
	label.TextXAlignment = Enum.TextXAlignment.Left
	label.TextColor3 = Color3.new(1, 1, 1)
	label.Text = ""
	label.Parent = gui

	local fade = Instance.new("Frame")
	fade.Name = "Fade"
	fade.Size = UDim2.fromScale(1, 1)
	fade.BackgroundColor3 = Color3.new(0, 0, 0)
	fade.BackgroundTransparency = 1
	fade.BorderSizePixel = 0
	fade.ZIndex = 10
	fade.Parent = gui
	gui.Parent = playerGui

	local self = {}
	self.gui = gui
	function self.setText(text: string)
		label.Text = text
	end
	-- Presentation only: never gate game logic on tween completion, the simulation runs on fixed steps.
	function self.fadeTo(opaque: boolean, seconds: number, onDone: (() -> ())?): Tween
		local tween = TweenService:Create(fade, TweenInfo.new(seconds), { BackgroundTransparency = if opaque then 0 else 1 })
		if onDone then
			tween.Completed:Once(function(state)
				if state == Enum.PlaybackState.Completed then onDone() end -- a cancelled fade must not trigger its callback
			end)
		end
		tween:Play()
		return tween
	end
	return self
end

return UI
