--!strict
-- Runs the pure runtime unit tests with the plain luau CLI: tools\bin\luau.exe tests/luau/run.luau
-- Each test file returns function(test) and registers cases via test(name, fn(t)).
local modules = {
	"test_events", "test_state", "test_entities", "test_timers", "test_animation", "test_camera",
	"test_save", "test_input", "test_diagnostics", "test_scene", "test_resources",
	"test_collision2d", "test_tilemap", "test_parallax", "test_plane25d", "test_coords", "test_physics3d", "test_gameloop",
}

local function show(v: any): string
	return if type(v) == "string" then string.format("%q", v) else tostring(v)
end

local t = {}
function t.eq(actual: any, expected: any, msg: string?)
	if actual ~= expected then
		error(`{msg or "eq"}: expected {show(expected)}, got {show(actual)}`, 2)
	end
end
function t.near(actual: number, expected: number, eps: number?, msg: string?)
	if math.abs(actual - expected) > (eps or 1e-9) then
		error(`{msg or "near"}: expected {expected}, got {actual}`, 2)
	end
end
function t.ok(cond: any, msg: string?)
	if not cond then
		error(msg or "expected truthy", 2)
	end
end
function t.throws(fn: () -> any, pattern: string?)
	local okRun, err = pcall(fn)
	if okRun then
		error("expected an error", 2)
	end
	if pattern and not string.find(tostring(err), pattern, 1, true) then
		error(`error {show(tostring(err))} does not contain {show(pattern)}`, 2)
	end
end
function t.list(actual: { any }, expected: { any }, msg: string?)
	local a, e = table.concat(actual :: any, ","), table.concat(expected :: any, ",")
	if #actual ~= #expected or a ~= e then
		error(`{msg or "list"}: expected [{e}], got [{a}]`, 2)
	end
end

local passed, failed = 0, {}
for _, name in modules do
	local register = (require :: any)("./" .. name)
	register(function(caseName: string, fn: (any) -> ())
		local ok, err = pcall(fn, t)
		if ok then
			passed += 1
		else
			table.insert(failed, `{name} :: {caseName}: {err}`)
		end
	end)
end

for _, f in failed do
	print("FAIL " .. f)
end
print(`luau tests: {passed} passed, {#failed} failed`)
if #failed > 0 then
	error(`{#failed} test(s) failed`, 0)
end
