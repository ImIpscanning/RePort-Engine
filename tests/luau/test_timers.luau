local Timers = require("../../runtime/common/Timers")

return function(test)
	test("after fires exactly on its frame once", function(t)
		local ts, fired = Timers.new(60), {}
		ts:after(3, function() table.insert(fired, ts.frame) end)
		for _ = 1, 10 do ts:step() end
		t.list(fired, { 3 })
	end)
	test("every repeats; seconds convert at step rate; cancel", function(t)
		local ts, fired = Timers.new(60), {}
		local id = ts:everySeconds(0.5, function() table.insert(fired, ts.frame) end)
		for _ = 1, 90 do ts:step() end
		t.list(fired, { 30, 60, 90 })
		ts:cancel(id)
		for _ = 1, 60 do ts:step() end
		t.eq(#fired, 3)
	end)
	test("same-frame timers fire in creation order; cancel inside callback", function(t)
		local ts, log = Timers.new(30), {}
		local idB
		ts:after(2, function() table.insert(log, "a"); ts:cancel(idB) end)
		idB = ts:after(2, function() table.insert(log, "b") end)
		ts:after(2, function() table.insert(log, "c") end)
		ts:step(); ts:step()
		t.list(log, { "a", "c" })
	end)
	test("invalid frame counts error; tiny seconds round up to 1 frame", function(t)
		local ts, n = Timers.new(60), 0
		t.throws(function() ts:after(0, function() end) end, "frames must be")
		t.throws(function() ts:every(1.5, function() end) end, "frames must be")
		ts:afterSeconds(0.001, function() n += 1 end)
		ts:step()
		t.eq(n, 1)
	end)
	test("a failing timer does not skip the others; clear cancels all", function(t)
		local ts = Timers.new(60)
		local n = 0
		ts:after(1, function() error("boom") end)
		ts:after(1, function() n += 1 end)
		ts:step()
		t.eq(n, 1)
		ts:every(1, function() n += 1 end)
		ts:clear()
		ts:step()
		t.eq(n, 1)
	end)
end
