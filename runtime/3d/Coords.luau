--!strict
-- RePort runtime/3d: pure convention conversion. Source = Z-up right-handed metres (e.g. Blender);
-- Roblox = Y-up right-handed studs, 1 stud = 0.28 m. Basis change (a proper rotation, no mirroring):
--   roblox.x = src.x, roblox.y = src.z, roblox.z = -src.y
local Coords = {}

Coords.METRES_PER_STUD = 0.28

function Coords.metresToStuds(m: number): number
	return m / Coords.METRES_PER_STUD
end

function Coords.studsToMetres(s: number): number
	return s * Coords.METRES_PER_STUD
end

function Coords.zUpMetresToRobloxStuds(x: number, y: number, z: number): (number, number, number)
	local k = 1 / Coords.METRES_PER_STUD
	return x * k, z * k, -y * k
end

function Coords.robloxStudsToZUpMetres(x: number, y: number, z: number): (number, number, number)
	local k = Coords.METRES_PER_STUD
	return x * k, -z * k, y * k
end

-- Directions/axes: same basis change without scaling.
function Coords.zUpDirToRoblox(x: number, y: number, z: number): (number, number, number)
	return x, z, -y
end

function Coords.robloxDirToZUp(x: number, y: number, z: number): (number, number, number)
	return x, -z, y
end

-- Quaternions (w, x, y, z): the basis change is a rotation, so the vector part converts like a direction.
function Coords.zUpQuatToRoblox(w: number, x: number, y: number, z: number): (number, number, number, number)
	return w, x, z, -y
end

function Coords.robloxQuatToZUp(w: number, x: number, y: number, z: number): (number, number, number, number)
	return w, x, -z, y
end

return Coords
