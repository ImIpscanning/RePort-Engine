--!strict
-- RePort runtime/common: deterministic save format (JSON subset). Object keys are sorted and numbers
-- use %.17g so identical data always produces byte-identical output that round-trips exactly.
-- Tables are arrays (keys 1..n) or string-keyed objects; functions, cycles, NaN/inf and nil holes are rejected.
local Save = {}

local function encodeString(s: string): string
	return '"' .. string.gsub(s, '[%c"\\]', function(c: string): string
		return string.format("\\u%04x", string.byte(c))
	end) .. '"'
end

local function encode(v: any, visiting: { [any]: boolean }, path: string): string
	local t = type(v)
	if t == "boolean" then
		return tostring(v)
	elseif t == "number" then
		if v ~= v or v == math.huge or v == -math.huge then
			error(`Save: non-finite number at {path}`, 0)
		end
		return string.format("%.17g", v)
	elseif t == "string" then
		return encodeString(v)
	elseif t ~= "table" then
		error(`Save: cannot serialize {t} at {path}`, 0)
	end
	if visiting[v] then
		error(`Save: cycle at {path}`, 0)
	end
	visiting[v] = true
	local count, keys = 0, {}
	for k in v do
		count += 1
		if type(k) == "string" then
			table.insert(keys, k)
		elseif type(k) ~= "number" then
			error(`Save: unsupported key type {type(k)} at {path}`, 0)
		end
	end
	local parts = {}
	if #keys == 0 then
		for i = 1, count do
			if v[i] == nil then
				error(`Save: array at {path} is not a sequence 1..n`, 0)
			end
			parts[i] = encode(v[i], visiting, `{path}[{i}]`)
		end
		visiting[v] = nil
		return "[" .. table.concat(parts, ",") .. "]"
	end
	if #keys ~= count then
		error(`Save: table at {path} mixes number and string keys`, 0)
	end
	table.sort(keys)
	for i, k in keys do
		parts[i] = encodeString(k) .. ":" .. encode(v[k], visiting, `{path}.{k}`)
	end
	visiting[v] = nil
	return "{" .. table.concat(parts, ",") .. "}"
end

function Save.serialize(data: any, version: number): string
	return encode({ version = version, data = data }, {}, "$")
end

local function decode(s: string): any
	local pos = 1
	local value: () -> any

	local function fail(msg: string): never
		error(`Save: {msg} at byte {pos}`, 0)
	end
	local function expect(lit: string)
		if string.sub(s, pos, pos + #lit - 1) ~= lit then
			fail(`expected '{lit}'`)
		end
		pos += #lit
	end
	local function str(): string
		pos += 1
		local out = {}
		while true do
			local c = string.sub(s, pos, pos)
			if c == "" then
				fail("unterminated string")
			elseif c == '"' then
				pos += 1
				return table.concat(out)
			elseif c == "\\" then
				local hex = string.match(s, "^u00(%x%x)", pos + 1)
				if not hex then
					fail("unsupported escape")
				end
				table.insert(out, string.char(tonumber(hex, 16) :: number))
				pos += 6
			else
				table.insert(out, c)
				pos += 1
			end
		end
	end
	function value(): any
		local c = string.sub(s, pos, pos)
		if c == "{" then
			pos += 1
			local obj = {}
			if string.sub(s, pos, pos) == "}" then
				pos += 1
				return obj
			end
			while true do
				if string.sub(s, pos, pos) ~= '"' then
					fail("expected key")
				end
				local k = str()
				expect(":")
				obj[k] = value()
				if string.sub(s, pos, pos) == "," then
					pos += 1
				else
					expect("}")
					return obj
				end
			end
		elseif c == "[" then
			pos += 1
			local arr = {}
			if string.sub(s, pos, pos) == "]" then
				pos += 1
				return arr
			end
			while true do
				table.insert(arr, value())
				if string.sub(s, pos, pos) == "," then
					pos += 1
				else
					expect("]")
					return arr
				end
			end
		elseif c == '"' then
			return str()
		elseif c == "t" then
			expect("true")
			return true
		elseif c == "f" then
			expect("false")
			return false
		end
		local num = string.match(s, "^-?%d+%.?%d*[eE]?[-+]?%d*", pos)
		local n = num and tonumber(num)
		if not n then
			fail("unexpected character")
		end
		pos += #(num :: string)
		return n
	end

	local result = value()
	if pos <= #s then
		fail("trailing data")
	end
	return result
end

-- Returns data and its schema version. With expectedVersion, a mismatch is an error so callers migrate explicitly.
function Save.deserialize(s: string, expectedVersion: number?): (any, number)
	local root = decode(s)
	if type(root) ~= "table" or type(root.version) ~= "number" or root.data == nil then
		error("Save: missing version/data envelope", 2)
	end
	if expectedVersion and root.version ~= expectedVersion then
		error(`Save: schema version {root.version}, expected {expectedVersion}`, 2)
	end
	return root.data, root.version
end

return Save
