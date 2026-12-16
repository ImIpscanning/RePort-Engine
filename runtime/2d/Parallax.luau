--!strict
-- RePort runtime/2d: pure parallax offsets. factor 0 = fixed to screen, 1 = moves with the world.
local Parallax = {}

-- wrap: repeat width/height of the layer image; offsets are kept in (-wrap, 0] for tiling backgrounds.
export type Layer = { factorX: number, factorY: number, wrapX: number?, wrapY: number? }

function Parallax.offsets(camX: number, camY: number, layers: { Layer }): { { number } }
	local out = {}
	for i, l in layers do
		local ox, oy = -camX * l.factorX, -camY * l.factorY
		if l.wrapX then
			ox = -((-ox) % l.wrapX)
		end
		if l.wrapY then
			oy = -((-oy) % l.wrapY)
		end
		out[i] = { ox, oy }
	end
	return out
end

return Parallax
