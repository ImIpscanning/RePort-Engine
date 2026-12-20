local Physics3D = require("../../runtime/3d/Physics3D")

return function(test)
	test("walking on a floor whose top rounds badly keeps moving (no edge teleport)", function(t)
		-- floor top 0.1 and half height 0.35: (0.1 + 0.35) - 0.35 < 0.1 in binary floating point
		local w = Physics3D.newWorld({ 0, -10, 0 })
		table.insert(w.statics, { min = { -50, -1, -5 }, max = { 50, 0.1, 5 } })
		local b = Physics3D.newBody({ 0, 2, 0 }, { 0.7, 0.7, 0.7 })
		table.insert(w.bodies, b)
		for _ = 1, 120 do Physics3D.step(w, 1 / 60) end
		b.vel[1] = 3
		for _ = 1, 60 do b.vel[1] = 3; Physics3D.step(w, 1 / 60) end
		t.ok(b.pos[1] > 2.9 and b.pos[1] < 3.1, `x = {b.pos[1]} (expected about 3)`)
	end)
	test("falls under gravity and lands on a static floor", function(t)
		local w = Physics3D.newWorld({ 0, -10, 0 })
		table.insert(w.statics, { min = { -10, -1, -10 }, max = { 10, 0, 10 } })
		local b = Physics3D.newBody({ 0, 5, 0 }, { 1, 2, 1 })
		table.insert(w.bodies, b)
		local landed = false
		for _ = 1, 120 do
			Physics3D.step(w, 1 / 60)
			if b.contacts[2] == -1 then landed = true end
		end
		t.ok(landed, "never landed")
		t.eq(b.pos[2], 1) -- centre = floor top + half height
		t.eq(b.vel[2], 0)
	end)
	test("semi-implicit Euler: exact first step values", function(t)
		local w = Physics3D.newWorld({ 0, -10, 0 })
		local b = Physics3D.newBody({ 0, 0, 0 }, { 1, 1, 1 })
		b.vel[1] = 2
		table.insert(w.bodies, b)
		Physics3D.step(w, 0.5)
		t.eq(b.vel[2], -5)
		t.eq(b.pos[2], -2.5)
		t.eq(b.pos[1], 1)
	end)
	test("wall blocks X; native bodies are not integrated", function(t)
		local w = Physics3D.newWorld({ 0, 0, 0 })
		table.insert(w.statics, { min = { 5, -5, -5 }, max = { 6, 5, 5 } })
		local b = Physics3D.newBody({ 0, 0, 0 }, { 2, 2, 2 })
		b.vel[1] = 30
		local n = Physics3D.newBody({ 0, 0, 0 }, { 1, 1, 1 }, "native")
		n.vel[1] = 30
		table.insert(w.bodies, b); table.insert(w.bodies, n)
		for _ = 1, 20 do Physics3D.step(w, 1 / 60) end
		t.eq(b.pos[1], 4)
		t.eq(b.contacts[1], 0) -- contact only reported on the step it happened
		t.eq(n.pos[1], 0)
	end)
	test("deterministic: two identical runs match bit for bit", function(t)
		local function run()
			local w = Physics3D.newWorld()
			table.insert(w.statics, { min = { -50, -1, -50 }, max = { 50, 0, 50 } })
			local b = Physics3D.newBody({ 0, 20, 0 }, { 2, 5, 2 })
			b.vel = { 3.3, 7.1, -1.7 }
			table.insert(w.bodies, b)
			for _ = 1, 300 do Physics3D.step(w, 1 / 60) end
			return string.format("%.17g,%.17g,%.17g", b.pos[1], b.pos[2], b.pos[3])
		end
		t.eq(run(), run())
	end)
end
