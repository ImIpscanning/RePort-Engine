local Tilemap = require("../../runtime/2d/Tilemap")

local legend = { ["."] = { solid = false }, ["#"] = { solid = true }, ["C"] = { solid = false, kind = "coin" } }

return function(test)
	test("isSolid uses 0-based coords and legend", function(t)
		local m = Tilemap.fromStrings({ "..#", ".C#", "###" }, legend)
		t.eq(m.width, 3)
		t.eq(m.height, 3)
		t.eq(m:isSolid(2, 0), true)
		t.eq(m:isSolid(0, 0), false)
		t.eq(m:tile(1, 1), "C")
		t.eq(m.legend[m:tile(1, 1) :: string].kind, "coin")
	end)
	test("out-of-bounds policies", function(t)
		local rows = { ".." }
		t.eq(Tilemap.fromStrings(rows, legend):isSolid(-1, 0), true)
		t.eq(Tilemap.fromStrings(rows, legend, "empty"):isSolid(2, 0), false)
		local strict = Tilemap.fromStrings(rows, legend, "error")
		t.throws(function() strict:isSolid(0, 1) end, "outside 2x1")
	end)
	test("validation", function(t)
		t.throws(function() Tilemap.fromStrings({ "..", "." }, legend) end, "row 2 has width 1")
		t.throws(function() Tilemap.fromStrings({ ".x" }, legend) end, "unknown character 'x'")
	end)
end
