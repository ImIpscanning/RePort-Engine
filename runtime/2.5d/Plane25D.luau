--!strict
-- RePort runtime/2.5d: gameplay stays 2D (x along the plane, y vertical) on a discrete set of depth lanes.
-- Only the mapping to world space adds depth; nothing here lets an entity leave its lane freely.
local Plane25D = {}

export type Config = {
	lanes: { number }, -- world Z (studs) of each lane, index 1 = front
	studsPerUnit: number,
	yDown: boolean?, -- true when the source game's Y grows downward (screen space)
}
export type Plane = {
	cfg: Config,
	switchLane: (self: Plane, lane: number, dir: number) -> number,
	toWorld: (self: Plane, x: number, y: number, lane: number) -> (number, number, number),
	fromWorld: (self: Plane, wx: number, wy: number) -> (number, number),
	approachDepth: (self: Plane, z: number, lane: number, maxStep: number) -> number,
}

local function laneZ(cfg: Config, lane: number): number
	local z = cfg.lanes[lane]
	if z == nil then
		error(`Plane25D: lane {lane} does not exist (have {#cfg.lanes})`, 3)
	end
	return z
end

function Plane25D.new(cfg: Config): Plane
	if #cfg.lanes == 0 then
		error("Plane25D: at least one lane is required", 2)
	end
	local ySign = if cfg.yDown then -1 else 1
	return {
		cfg = cfg,
		-- dir is -1/0/+1; clamped at the first/last lane instead of wrapping
		switchLane = function(self: Plane, lane: number, dir: number): number
			return math.clamp(lane + math.sign(dir), 1, #self.cfg.lanes)
		end,
		toWorld = function(self: Plane, x: number, y: number, lane: number): (number, number, number)
			local s = self.cfg.studsPerUnit
			return x * s, ySign * y * s, laneZ(self.cfg, lane)
		end,
		fromWorld = function(self: Plane, wx: number, wy: number): (number, number)
			local s = self.cfg.studsPerUnit
			return wx / s, ySign * wy / s
		end,
		-- Visual depth for an animated lane change: moves z toward the lane by at most maxStep per step.
		approachDepth = function(self: Plane, z: number, lane: number, maxStep: number): number
			local target = laneZ(self.cfg, lane)
			return z + math.clamp(target - z, -maxStep, maxStep)
		end,
	}
end

return Plane25D
