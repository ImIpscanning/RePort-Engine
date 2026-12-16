local Scene = require("../../runtime/common/Scene")

return function(test)
	test("push/pop/replace call enter/exit; update hits top only", function(t)
		local log = {}
		local function mk(name)
			return {
				name = name,
				enter = function(p) table.insert(log, "enter " .. name .. (p or "")) end,
				exit = function() table.insert(log, "exit " .. name) end,
				update = function() table.insert(log, "update " .. name) end,
			}
		end
		local s = Scene.new()
		s:push(mk("title"))
		s:push(mk("pause"), "!")
		s:update(1)
		t.eq(s:pop().name, "pause")
		s:replace(mk("level"))
		s:update(1)
		t.list(log, { "enter title", "enter pause!", "update pause", "exit pause", "exit title", "enter level", "update level" })
		t.eq(#s.scenes, 1)
	end)
	test("pop on empty stack returns nil", function(t)
		local s = Scene.new()
		t.eq(s:pop(), nil)
		s:update(1)
	end)
end
