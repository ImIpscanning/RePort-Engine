--!strict
-- RePort runtime: composes a tile screen into shade indices (one byte per pixel), the subset of a Game Boy (DMG)
-- picture that tile-based homebrew ports use: one 8x8-tile background layer, then 8x8 sprites on top with colour 0
-- transparent. Overlapping sprites follow the DMG rule: smaller X wins, then the lower OAM index.
-- Not modelled: scrolling, the window layer, 8x16 sprites, flips, BG-over-OBJ priority, the 10-sprites-per-line limit.
local TileScreen = {}

export type Sprite = { x: number, y: number, tile: number, index: number }

function TileScreen.compose(out: buffer, w: number, h: number, tiles: { { number } }, bgAt: (number) -> number, sprites: { Sprite })
	local cols = w // 8
	for ty = 0, h // 8 - 1 do
		for tx = 0, cols - 1 do
			local t = tiles[bgAt(ty * cols + tx) + 1]
			for py = 0, 7 do
				local row = (ty * 8 + py) * w + tx * 8
				for px = 0, 7 do
					buffer.writeu8(out, row + px, t[py * 8 + px + 1])
				end
			end
		end
	end
	-- draw losers first so the winner ends on top
	local order = table.clone(sprites)
	table.sort(order, function(a: Sprite, b: Sprite): boolean
		if a.x ~= b.x then
			return a.x > b.x
		end
		return a.index > b.index
	end)
	for _, s in order do
		local t = tiles[s.tile + 1]
		for py = 0, 7 do
			local y = s.y + py
			if y >= 0 and y < h then
				for px = 0, 7 do
					local x = s.x + px
					local c = t[py * 8 + px + 1]
					if c ~= 0 and x >= 0 and x < w then
						buffer.writeu8(out, y * w + x, c)
					end
				end
			end
		end
	end
end

return TileScreen
