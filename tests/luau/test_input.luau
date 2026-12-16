local Input = require("../../runtime/common/Input")

return function(test)
	test("action is down if any bound key is down", function(t)
		local down = { D = true }
		local r = Input.resolve({ left = { "A", "Left" }, right = { "D", "Right" }, jump = {} }, function(k) return down[k] == true end)
		t.eq(r.left, false)
		t.eq(r.right, true)
		t.eq(r.jump, false)
	end)
	test("keyReader calls IsKeyDown on the service", function(t)
		local fake = { IsKeyDown = function(_, k) return k == "Space" end }
		local isDown = Input.keyReader(fake)
		t.eq(isDown("Space"), true)
		t.eq(isDown("W"), false)
	end)
end
