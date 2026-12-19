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

export type PalSprite = { x: number, y: number, tile: number, index: number, pal: number, flip: boolean }

-- NES-style picture (one byte per pixel = 2C02 colour index): background tiles take their palette from a 16x16 attribute
-- block (palAt(block) -> 0..3), colour 0 of every palette shows the backdrop bgPal[1]; 8x8 sprites with their own
-- palette, optional horizontal flip, colour 0 transparent, lower OAM index on top.
-- Not modelled: scrolling, 8x16 sprites, vertical flip, BG-over-sprite priority, the 8-sprites-per-line limit.
function TileScreen.composePal(out: buffer, w: number, h: number, tiles: { { number } }, bgAt: (number) -> number,
	palAt: (number) -> number, bgPal: { number }, sprites: { PalSprite }, sprPal: { number })
	local cols = w // 8
	for ty = 0, h // 8 - 1 do
		for tx = 0, cols - 1 do
			local t = tiles[bgAt(ty * cols + tx) + 1]
			local base = palAt((ty // 2) * (w // 16) + tx // 2) * 4
			for py = 0, 7 do
				local row = (ty * 8 + py) * w + tx * 8
				for px = 0, 7 do
					local c = t[py * 8 + px + 1]
					buffer.writeu8(out, row + px, if c == 0 then bgPal[1] else bgPal[base + c + 1])
				end
			end
		end
	end
	local order = table.clone(sprites)
	table.sort(order, function(a: PalSprite, b: PalSprite): boolean
		return a.index > b.index
	end)
	for _, s in order do
		local t = tiles[s.tile + 1]
		for py = 0, 7 do
			local y = s.y + py
			if y >= 0 and y < h then
				for px = 0, 7 do
					local x = s.x + px
					local c = t[py * 8 + (if s.flip then 7 - px else px) + 1]
					if c ~= 0 and x >= 0 and x < w then
						buffer.writeu8(out, y * w + x, sprPal[s.pal * 4 + c + 1])
					end
				end
			end
		end
	end
end

export type Layer = { at: (number, number) -> number, pal: (number, number) -> number }

-- SNES-style picture (one byte per pixel = CGRAM index): BG layers listed back to front, each 8x8 cell with its own
-- palette (16 colours: index = pal * 16 + colour), colour 0 transparent; where every layer is transparent the
-- backdrop CGRAM[0] shows. Sprites use palettes 8-15 (index = 128 + pal * 16 + colour), lower OAM index on top.
-- Not modelled: scrolling, tile flips/priority bits, 16x16+ sprites, colour math, the 32-sprites-per-line limit.
function TileScreen.composeLayers(out: buffer, w: number, h: number, tiles: { { number } }, layers: { Layer }, sprites: { PalSprite })
	buffer.fill(out, 0, 0)
	local cols = w // 8
	for _, layer in layers do
		for ty = 0, h // 8 - 1 do
			for tx = 0, cols - 1 do
				local id = layer.at(tx, ty)
				if id ~= 0 then
					local t = tiles[id + 1]
					local base = layer.pal(tx, ty) * 16
					for py = 0, 7 do
						local row = (ty * 8 + py) * w + tx * 8
						for px = 0, 7 do
							local c = t[py * 8 + px + 1]
							if c ~= 0 then
								buffer.writeu8(out, row + px, base + c)
							end
						end
					end
				end
			end
		end
	end
	local order = table.clone(sprites)
	table.sort(order, function(a: PalSprite, b: PalSprite): boolean
		return a.index > b.index
	end)
	for _, s in order do
		local t = tiles[s.tile + 1]
		for py = 0, 7 do
			local y = s.y + py
			if y >= 0 and y < h then
				for px = 0, 7 do
					local x = s.x + px
					local c = t[py * 8 + (if s.flip then 7 - px else px) + 1]
					if c ~= 0 and x >= 0 and x < w then
						buffer.writeu8(out, y * w + x, 128 + s.pal * 16 + c)
					end
				end
			end
		end
	end
end

return TileScreen
