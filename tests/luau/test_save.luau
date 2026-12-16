local Save = require("../../runtime/common/Save")

local function deepEq(a: any, b: any): boolean
	if type(a) ~= "table" or type(b) ~= "table" then
		return a == b
	end
	for k, v in a do
		if not deepEq(v, b[k]) then return false end
	end
	for k in b do
		if a[k] == nil then return false end
	end
	return true
end

return function(test)
	test("deterministic sorted output", function(t)
		local a = { zeta = 1, alpha = { 3, 2, 1 }, mid = { b = true, a = "x" } }
		local b = { mid = { a = "x", b = true }, alpha = { 3, 2, 1 }, zeta = 1 }
		local s = Save.serialize(a, 2)
		t.eq(s, Save.serialize(b, 2))
		t.eq(s, '{"data":{"alpha":[3,2,1],"mid":{"a":"x","b":true},"zeta":1},"version":2}')
	end)
	test("round trip including tricky strings and floats", function(t)
		local data = { s = 'q"uo\\te\n\0tab\t\200', f = 0.1, neg = -1.5e-300, big = 2 ^ 53, nested = { { {} } }, no = false }
		local back, v = Save.deserialize(Save.serialize(data, 7), 7)
		t.eq(v, 7)
		t.ok(deepEq(back, data), "round trip mismatch")
		t.eq(back.f, 0.1)
		t.eq(back.s, data.s)
	end)
	test("rejects functions, cycles, holes, mixed keys, non-finite", function(t)
		t.throws(function() Save.serialize({ f = function() end }, 1) end, "cannot serialize function")
		local cyc = {}
		cyc.self = cyc
		t.throws(function() Save.serialize(cyc, 1) end, "cycle")
		t.throws(function() Save.serialize({ [1] = 1, [3] = 3 }, 1) end, "sequence")
		t.throws(function() Save.serialize({ 1, x = 2 }, 1) end, "mixes")
		t.throws(function() Save.serialize({ n = 0 / 0 }, 1) end, "non-finite")
		local shared = { 1 }
		Save.serialize({ a = shared, b = shared }, 1) -- shared but acyclic is fine
	end)
	test("version mismatch and malformed input", function(t)
		local s = Save.serialize({ x = 1 }, 1)
		t.throws(function() Save.deserialize(s, 2) end, "schema version 1, expected 2")
		t.throws(function() Save.deserialize('{"version":1}') end, "envelope")
		t.throws(function() Save.deserialize(s .. "x") end, "trailing")
		t.throws(function() Save.deserialize('{"data":nul,"version":1}') end)
	end)
end
