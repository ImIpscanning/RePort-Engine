--!strict
-- RePort runtime/common: fixed-step game loop. Simulation is decoupled from rendering so the
-- ported game advances exactly one reference frame per step regardless of Roblox frame rate.
local GameLoop = {}

export type Loop = {
	stepSeconds: number,
	maxCatchUp: number,
	accumulator: number,
	frames: number,
	advance: (self: Loop, dt: number, simulate: () -> ()) -> number,
}

local function advance(self: Loop, dt: number, simulate: () -> ()): number
	if not (dt >= 0 and dt < math.huge) then return 0 end -- NaN/negative/inf dt would poison the accumulator forever
	self.accumulator += dt
	local n = 0
	while self.accumulator >= self.stepSeconds and n < self.maxCatchUp do
		simulate()
		self.accumulator -= self.stepSeconds
		n += 1
		self.frames += 1
	end
	if n == self.maxCatchUp and self.accumulator >= self.stepSeconds then
		self.accumulator = 0 -- drop backlog instead of spiralling on slow machines
	end
	return n
end

function GameLoop.new(hz: number, maxCatchUp: number?): Loop
	assert(hz > 0 and (maxCatchUp == nil or maxCatchUp >= 1), "GameLoop.new: hz must be > 0 and maxCatchUp >= 1")
	return {
		stepSeconds = 1 / hz,
		maxCatchUp = maxCatchUp or 5,
		accumulator = 0,
		frames = 0,
		advance = advance,
	}
end

-- Binds the loop to RunService. Returns the connection so callers can disconnect (safe cancel).
function GameLoop.run(loop: Loop, simulate: () -> (), render: () -> ()): RBXScriptConnection
	local RunService = game:GetService("RunService")
	return RunService.RenderStepped:Connect(function(dt: number)
		loop:advance(dt, simulate)
		render()
	end)
end

return GameLoop
