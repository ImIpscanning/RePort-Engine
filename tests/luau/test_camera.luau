local Camera = require("../../runtime/common/Camera")

return function(test)
	test("deadzone: no move inside, follows edge outside", function(t)
		local c = Camera.follow({ 0, 0 }, { 3, -1 }, { deadzone = { 4, 2 } })
		t.list(c, { 0, 0 })
		c = Camera.follow({ 0, 0 }, { 10, -5 }, { deadzone = { 4, 2 } })
		t.list(c, { 6, -3 })
	end)
	test("smoothing covers a fraction per step", function(t)
		local c = Camera.follow({ 0, 0, 0 }, { 10, 20, -10 }, { smoothing = 0.25 })
		t.list(c, { 2.5, 5, -2.5 })
	end)
	test("clamps to level bounds; centres when level smaller than view", function(t)
		local opts = { levelMin = { 0, 0 }, levelMax = { 100, 10 }, halfView = { 20, 15 } }
		local c = Camera.follow({ 50, 5 }, { 95, 5 }, opts)
		t.eq(c[1], 80)
		t.eq(c[2], 5) -- level height 10 < view 30 -> centre
		c = Camera.follow({ 50, 5 }, { -40, 5 }, opts)
		t.eq(c[1], 20)
	end)
end
