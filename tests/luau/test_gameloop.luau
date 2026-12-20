local GameLoop = require("../../runtime/common/GameLoop")

return function(test)
	test("fixed steps independent of render dt", function(t)
		local l = GameLoop.new(60)
		local n = 0
		for _ = 1, 120 do l:advance(1 / 120, function() n += 1 end) end -- 120 Hz render, 1 s
		t.eq(n, 60)
	end)
	test("spiral clamp drops only a real backlog", function(t)
		local l = GameLoop.new(10, 2)
		local n = 0
		t.eq(l:advance(1.0, function() n += 1 end), 2) -- 10 steps due, 2 run, backlog dropped
		t.eq(l.accumulator, 0)
		local l2 = GameLoop.new(10, 2)
		l2:advance(0.25, function() end) -- exactly 2 steps + 0.05 remainder: not a backlog
		t.ok(math.abs(l2.accumulator - 0.05) < 1e-9, `remainder kept, got {l2.accumulator}`)
	end)
	test("bad dt is ignored", function(t)
		local l = GameLoop.new(60)
		t.eq(l:advance(0 / 0, function() end), 0)
		t.eq(l:advance(-1, function() end), 0)
		t.eq(l.accumulator, 0)
	end)
end
