local Parallax = require("../../runtime/2d/Parallax")

return function(test)
	test("offsets scale with factor and wrap", function(t)
		local o = Parallax.offsets(100, 40, {
			{ factorX = 0, factorY = 0 },
			{ factorX = 0.5, factorY = 0.25 },
			{ factorX = 1, factorY = 1, wrapX = 64 },
		})
		t.eq(o[1][1], 0)
		t.eq(o[2][1], -50)
		t.eq(o[2][2], -10)
		t.eq(o[3][1], -36) -- 100 mod 64
		t.eq(o[3][2], -40)
	end)
	test("wrap with negative camera stays in (-wrap, 0]", function(t)
		local o = Parallax.offsets(-10, 0, { { factorX = 1, factorY = 0, wrapX = 64 } })
		t.eq(o[1][1], -54)
	end)
end
