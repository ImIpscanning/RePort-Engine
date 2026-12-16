--!strict
-- RePort runtime/common: pure camera follow math for any dimension (vectors are arrays: {x, y} or {x, y, z}).
local Camera = {}

export type FollowOptions = {
	deadzone: { number }?, -- half-extents per axis; target may move this far from the centre before the camera follows
	smoothing: number?, -- fraction of the remaining distance covered per step: 1 = snap, 0 = frozen
	levelMin: { number }?, -- level bounds; with halfView the camera never shows outside them
	levelMax: { number }?,
	halfView: { number }?,
}

function Camera.follow(cam: { number }, target: { number }, opts: FollowOptions?): { number }
	local o: FollowOptions = opts or {}
	local s = o.smoothing or 1
	local out = {}
	for i = 1, #cam do
		local desired = cam[i]
		local dz = if o.deadzone then o.deadzone[i] else 0
		if target[i] > desired + dz then
			desired = target[i] - dz
		elseif target[i] < desired - dz then
			desired = target[i] + dz
		end
		local v = cam[i] + (desired - cam[i]) * s
		if o.levelMin and o.levelMax then
			local half = if o.halfView then o.halfView[i] else 0
			local lo, hi = o.levelMin[i] + half, o.levelMax[i] - half
			v = if lo > hi then (o.levelMin[i] + o.levelMax[i]) / 2 else math.clamp(v, lo, hi)
		end
		out[i] = v
	end
	return out
end

return Camera
