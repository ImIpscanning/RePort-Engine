local Events = require("../../runtime/common/Events")

return function(test)
	test("fires in connection order with args", function(t)
		local e, log = Events.new(), {}
		e:connect(function(x) table.insert(log, "a" .. x) end)
		e:connect(function(x) table.insert(log, "b" .. x) end)
		e:fire(1)
		t.list(log, { "a1", "b1" })
	end)
	test("disconnect during fire skips later handler and is safe", function(t)
		local e, log = Events.new(), {}
		local c2
		e:connect(function() table.insert(log, "a"); c2:disconnect() end)
		c2 = e:connect(function() table.insert(log, "b") end)
		e:connect(function() table.insert(log, "c") end)
		e:fire()
		e:fire()
		t.list(log, { "a", "c", "a", "c" })
		c2:disconnect() -- double disconnect is a no-op
		t.eq(#e.connections, 2)
	end)
	test("connect during fire runs from next fire", function(t)
		local e, n = Events.new(), 0
		e:connect(function() e:connect(function() n += 1 end) end)
		e:fire()
		t.eq(n, 0)
		e:fire()
		t.eq(n, 1)
	end)
	test("disconnectAll", function(t)
		local e, n = Events.new(), 0
		e:connect(function() n += 1 end)
		e:disconnectAll()
		e:fire()
		t.eq(n, 0)
	end)
	test("a failing handler does not stop the others", function(t)
		local e = Events.new()
		local n = 0
		e:connect(function() error("boom") end)
		e:connect(function() n += 1 end)
		e:fire()
		t.eq(n, 1)
	end)
end
