local State = require("../../runtime/common/State")

return function(test)
	test("enter/exit order, update-driven transition, history", function(t)
		local log = {}
		local ctx = { t = 0 }
		local m = State.new({
			idle = {
				enter = function(_, from) table.insert(log, "enter idle " .. tostring(from)) end,
				exit = function(_, to) table.insert(log, "exit idle->" .. to) end,
				update = function(c, dt) c.t += dt; return if c.t >= 2 then "run" else nil end,
			},
			run = { enter = function() table.insert(log, "enter run") end },
		}, "idle", ctx)
		m:update(1)
		t.eq(m.current, "idle")
		m:update(1)
		t.eq(m.current, "run")
		t.list(log, { "enter idle nil", "exit idle->run", "enter run" })
		t.eq(#m.history, 2)
		t.eq(m.history[2].from, "idle")
		t.eq(m.history[2].to, "run")
		t.eq(m.history[2].frame, 2)
	end)
	test("rejects disallowed and unknown transitions", function(t)
		local m = State.new({ a = { to = { "b" } }, b = {}, c = {} }, "a")
		t.throws(function() m:transition("c") end, "not allowed")
		t.throws(function() m:transition("zzz") end)
		m:transition("b")
		t.throws(function() m:transition("zzz") end, "unknown state")
		t.eq(m.current, "b")
	end)
	test("unknown initial state errors", function(t)
		t.throws(function() State.new({}, "nope") end, "unknown state")
	end)
end
