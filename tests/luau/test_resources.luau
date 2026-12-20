local Resources = require("../../runtime/common/Resources")

return function(test)
	test("normalizes ids and errors clearly", function(t)
		local r = Resources.new({ jump = 123, coin = "456", music = "rbxassetid://789", boss = false, empty = "" })
		t.eq(r:get("jump"), "rbxassetid://123")
		t.eq(r:get("coin"), "rbxassetid://456")
		t.eq(r:get("music"), "rbxassetid://789")
		t.eq(r:has("boss"), false)
		t.eq(r:tryGet("empty"), nil)
		t.throws(function() r:get("boss") end, "asset 'boss' has no Roblox id")
		t.throws(function() r:get("nope") end, "unknown asset 'nope'")
	end)
	test("registry does not alias the caller's manifest", function(t)
		local m = { coin = 123 }
		local r = Resources.new(m :: any)
		m.coin = nil
		t.ok(r:has("coin"), "registry changed when the caller mutated its table")
	end)
end
