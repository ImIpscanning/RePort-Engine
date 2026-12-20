--!strict
-- RePort runtime/common: timers counted in fixed simulation steps, never wall-clock time.
-- Seconds are converted to whole frames at the step rate so results do not depend on frame jitter.
local warnFn: (...any) -> () = (warn :: any) or print -- warn exists only inside Roblox; plain luau tests use print
local Timers = {}

type Timer = { id: number, due: number, period: number?, fn: () -> (), cancelled: boolean }
export type TimeSystem = {
	hz: number,
	frame: number,
	nextId: number,
	timers: { Timer },
	after: (self: TimeSystem, frames: number, fn: () -> ()) -> number,
	every: (self: TimeSystem, frames: number, fn: () -> ()) -> number,
	afterSeconds: (self: TimeSystem, seconds: number, fn: () -> ()) -> number,
	everySeconds: (self: TimeSystem, seconds: number, fn: () -> ()) -> number,
	cancel: (self: TimeSystem, id: number) -> (),
	step: (self: TimeSystem) -> (),
	clear: (self: TimeSystem) -> (),
}

local function checkFrames(frames: number): number
	if frames < 1 or frames ~= math.floor(frames) then
		error(`Timers: frames must be an integer >= 1, got {frames}`, 3)
	end
	return frames
end

local function schedule(self: TimeSystem, frames: number, period: number?, fn: () -> ()): number
	self.nextId += 1
	table.insert(self.timers, { id = self.nextId, due = self.frame + frames, period = period, fn = fn, cancelled = false })
	return self.nextId
end

local function after(self: TimeSystem, frames: number, fn: () -> ()): number
	return schedule(self, checkFrames(frames), nil, fn)
end

local function every(self: TimeSystem, frames: number, fn: () -> ()): number
	checkFrames(frames)
	return schedule(self, frames, frames, fn)
end

-- Rounds to the nearest frame (minimum 1): 0.5 s at 60 Hz is exactly 30 frames.
local function toFrames(self: TimeSystem, seconds: number): number
	return math.max(1, math.round(seconds * self.hz))
end

local function cancel(self: TimeSystem, id: number)
	for i, t in self.timers do
		if t.id == id then
			t.cancelled = true
			table.remove(self.timers, i)
			return
		end
	end
end

local function step(self: TimeSystem)
	self.frame += 1
	-- Timers are kept in id order; snapshot so callbacks may schedule/cancel safely.
	for _, t in table.clone(self.timers) do
		if not t.cancelled and t.due <= self.frame then
			if t.period then
				t.due += t.period
			else
				self:cancel(t.id)
			end
			local ok, err = pcall(t.fn) -- one failing timer must not skip the others due this frame
			if not ok then warnFn(`Timers: callback {t.id} failed: {err}`) end
		end
	end
end

function Timers.new(hz: number): TimeSystem
	local self: TimeSystem
	self = {
		hz = hz,
		frame = 0,
		nextId = 0,
		timers = {},
		after = after,
		every = every,
		afterSeconds = function(s: TimeSystem, seconds: number, fn: () -> ()): number
			return after(s, toFrames(s, seconds), fn)
		end,
		everySeconds = function(s: TimeSystem, seconds: number, fn: () -> ()): number
			return every(s, toFrames(s, seconds), fn)
		end,
		cancel = cancel,
		step = step,
		clear = function(s: TimeSystem)
			for _, t in s.timers do t.cancelled = true end
			table.clear(s.timers)
		end,
	}
	return self
end

return Timers
