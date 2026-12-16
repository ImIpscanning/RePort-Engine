--!strict
-- RePort runtime/2d: pure AABB collision. Boxes are {x, y, w, h} with (x, y) the top-left corner
-- in game units, game Y growing downward (same convention as Renderer2D).
local Collision2D = {}

export type Box = { x: number, y: number, w: number, h: number }
export type Contacts = { left: boolean, right: boolean, top: boolean, bottom: boolean }

-- Touching edges do not count as overlap, so a box resting on the floor is not "inside" it.
function Collision2D.overlaps(a: Box, b: Box): boolean
	return a.x < b.x + b.w and b.x < a.x + a.w and a.y < b.y + b.h and b.y < a.y + a.h
end

local function tileRange(lo: number, size: number, tile: number): (number, number)
	return math.floor(lo / tile), math.ceil((lo + size) / tile) - 1
end

local function hitsSolid(b: Box, tile: number, isSolid: (number, number) -> boolean): boolean
	local x0, x1 = tileRange(b.x, b.w, tile)
	local y0, y1 = tileRange(b.y, b.h, tile)
	for ty = y0, y1 do
		for tx = x0, x1 do
			if isSolid(tx, ty) then
				return true
			end
		end
	end
	return false
end

-- Moves box by (dx, dy) against a tile grid, X first then Y. Large moves are split into
-- sub-steps of at most one tile so fast bodies cannot tunnel through a single tile.
function Collision2D.moveAndCollide(box: Box, dx: number, dy: number, tile: number, isSolid: (number, number) -> boolean): (Box, Contacts)
	local b: Box = { x = box.x, y = box.y, w = box.w, h = box.h }
	local contacts: Contacts = { left = false, right = false, top = false, bottom = false }

	local steps = math.max(1, math.ceil(math.abs(dx) / tile))
	for _ = 1, steps do
		if dx == 0 then
			break
		end
		b.x += dx / steps
		if hitsSolid(b, tile, isSolid) then
			local x0, x1 = tileRange(b.x, b.w, tile)
			if dx > 0 then
				b.x = x1 * tile - b.w
				contacts.right = true
			else
				b.x = (x0 + 1) * tile
				contacts.left = true
			end
			break
		end
	end

	steps = math.max(1, math.ceil(math.abs(dy) / tile))
	for _ = 1, steps do
		if dy == 0 then
			break
		end
		b.y += dy / steps
		if hitsSolid(b, tile, isSolid) then
			local y0, y1 = tileRange(b.y, b.h, tile)
			if dy > 0 then
				b.y = y1 * tile - b.h
				contacts.bottom = true
			else
				b.y = (y0 + 1) * tile
				contacts.top = true
			end
			break
		end
	end
	return b, contacts
end

return Collision2D
