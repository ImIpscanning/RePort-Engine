local Diagnostics = require("../../runtime/common/Diagnostics")

return function(test)
	test("stats over ring buffer keep only the last N samples", function(t)
		local d = Diagnostics.new(4)
		t.eq(d:stats().count, 0)
		for _, v in { 100, 1, 2, 3, 4 } do d:record(v) end
		local s = d:stats()
		t.eq(s.count, 4)
		t.eq(s.max, 4) -- 100 was overwritten
		t.near(s.avg, 2.5)
	end)
	test("p95 nearest rank", function(t)
		local d = Diagnostics.new(100)
		for i = 1, 100 do d:record(i) end
		t.eq(d:stats().p95, 95)
	end)
	test("counters", function(t)
		local d = Diagnostics.new()
		d:increment("spawn"); d:increment("spawn", 4)
		t.eq(d:counter("spawn"), 5)
		t.eq(d:counter("none"), 0)
	end)
end
