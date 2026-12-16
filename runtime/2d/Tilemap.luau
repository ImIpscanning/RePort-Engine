--!strict
-- RePort runtime/2d: pure tile grid built from rows of characters. Tile coords are 0-based (tx, ty),
-- ty growing downward, matching Renderer2D.
local Tilemap = {}

export type OutOfBounds = "solid" | "empty" | "error"
-- legend: character -> tile info; `solid = true` marks collision tiles, other fields are free-form.
export type Legend = { [string]: { [string]: any } }
export type Map = {
	width: number,
	height: number,
	rows: { string },
	legend: Legend,
	outOfBounds: OutOfBounds,
	tile: (self: Map, tx: number, ty: number) -> string?,
	isSolid: (self: Map, tx: number, ty: number) -> boolean,
}

local function tile(self: Map, tx: number, ty: number): string?
	if tx < 0 or ty < 0 or tx >= self.width or ty >= self.height then
		if self.outOfBounds == "error" then
			error(`Tilemap: ({tx}, {ty}) is outside {self.width}x{self.height}`, 3)
		end
		return nil
	end
	return string.sub(self.rows[ty + 1], tx + 1, tx + 1)
end

local function isSolid(self: Map, tx: number, ty: number): boolean
	local c = tile(self, tx, ty)
	if c == nil then
		return self.outOfBounds == "solid"
	end
	return self.legend[c].solid == true
end

function Tilemap.fromStrings(rows: { string }, legend: Legend, outOfBounds: OutOfBounds?): Map
	local width = if rows[1] then #rows[1] else 0
	for y, row in rows do
		if #row ~= width then
			error(`Tilemap: row {y} has width {#row}, expected {width}`, 2)
		end
		for x = 1, #row do
			local c = string.sub(row, x, x)
			if not legend[c] then
				error(`Tilemap: unknown character '{c}' at row {y}, column {x}`, 2)
			end
		end
	end
	return {
		width = width,
		height = #rows,
		rows = rows,
		legend = legend,
		outOfBounds = outOfBounds or "solid",
		tile = tile,
		isSolid = isSolid,
	}
end

return Tilemap
