--!strict
-- RePort runtime/3d: pure deterministic fixed-step physics. Each body picks its owner via `mode`:
--   "simulated" -> integrated here (use for game logic that must match the source game frame by frame);
--   "native"    -> skipped here; Roblox physics owns it (only for cosmetic/non-authoritative objects).
-- Vectors are arrays {x, y, z}; positions are box centres, sizes are full extents. Y is up (Roblox).
local Physics3D = {}

export type Mode = "simulated" | "native"
export type Body = {
	mode: Mode,
	pos: { number },
	vel: { number },
	size: { number },
	contacts: { number }, -- per axis: -1 hit on the negative side, +1 positive side, 0 none (last step)
}
export type Box = { min: { number }, max: { number } }
export type World = { gravity: { number }, statics: { Box }, bodies: { Body } }

function Physics3D.newBody(pos: { number }, size: { number }, mode: Mode?): Body
	return { mode = mode or "simulated", pos = table.clone(pos), vel = { 0, 0, 0 }, size = table.clone(size), contacts = { 0, 0, 0 } }
end

function Physics3D.newWorld(gravity: { number }?): World
	return { gravity = gravity or { 0, -196.2, 0 }, statics = {}, bodies = {} }
end

local EPS = 1e-9

local function overlapsStatic(b: Body, s: Box): boolean
	for i = 1, 3 do
		local h = b.size[i] / 2
		-- EPS: after a hit pos = max + h, and (max + h) - h can round just below max; resting contact is not overlap
		if b.pos[i] + h <= s.min[i] + EPS or b.pos[i] - h >= s.max[i] - EPS then
			return false
		end
	end
	return true
end

-- shortcut: no continuous collision; a body moving more than a static's thickness per step can tunnel. Add sub-stepping if a game needs it.
local function stepBody(world: World, b: Body, dt: number)
	for i = 1, 3 do
		b.vel[i] += world.gravity[i] * dt
		b.contacts[i] = 0
	end
	-- Resolve per axis in X, Y, Z order so results do not depend on static ordering tie-breaks.
	for i = 1, 3 do
		local d = b.vel[i] * dt
		if d ~= 0 then
			b.pos[i] += d
			local h = b.size[i] / 2
			for _, s in world.statics do
				if overlapsStatic(b, s) then
					if d > 0 then
						b.pos[i] = s.min[i] - h
						b.contacts[i] = 1
					else
						b.pos[i] = s.max[i] + h
						b.contacts[i] = -1
					end
					b.vel[i] = 0
				end
			end
		end
	end
end

function Physics3D.step(world: World, dt: number)
	for _, b in world.bodies do
		if b.mode == "simulated" then
			stepBody(world, b, dt)
		end
	end
end

return Physics3D
