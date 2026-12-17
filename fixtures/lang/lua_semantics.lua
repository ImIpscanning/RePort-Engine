-- Lua semantics fixture (CC0): Lua 5.4 and the generated Luau must print the same lines.
local Vec = {}
Vec.__index = Vec
function Vec.new(x, y) return setmetatable({x = x, y = y}, Vec) end
function Vec.__add(a, b) return Vec.new(a.x + b.x, a.y + b.y) end
function Vec.__eq(a, b) return a.x == b.x and a.y == b.y end
function Vec.__tostring(v) return "(" .. v.x .. "," .. v.y .. ")" end
function Vec:len2() return self.x * self.x + self.y * self.y end
local a, b = Vec.new(1, 2), Vec.new(3, 4)
print(tostring(a + b), (a + b):len2(), a == Vec.new(1, 2), rawequal(a, Vec.new(1, 2)))

local function counter()
  local n = 0
  return function(step) n = n + (step or 1); return n end
end
local c = counter(); c(); c(5)
print(c(), select("#", 1, nil, 3), select(2, "a", "b", "c"))

local function sum(...)
  local t, s = {...}, 0
  for i = 1, #t do s = s + t[i] end
  return s, #t
end
print(sum(1, 2, 3, 4))

local co = coroutine.wrap(function(x)
  for i = 1, 3 do x = x + coroutine.yield(x * i) end
  return "done"
end)
print(co(1), co(10), co(100), co(1000))

local evens = {}
for i = 1, 10 do
  if i % 2 == 1 then goto continue end
  evens[#evens + 1] = i
  ::continue::
end
print(table.concat(evens, ","), #evens, math.fmod(7, 3))

print(5 & 3, 5 | 3, 5 ~ 3, ~0 & 0xFF, 1 << 4, 256 >> 4, 7 // 2, -7 // 2, -7 % 3, 2^10, 10 / 4)
print(0.1 + 0.2, 1 / 3, 1e100, 100, -0.5, math.huge, -math.huge, math.floor(3.7), math.max(3, 9, 2))
local t = {10, 20, 30, n = "x", [5] = 50}
local keys = 0
for k, v in pairs(t) do keys = keys + 1 end
print(#t >= 3, t.n, t[5], keys, ("%5.2f|%d|%s"):format(3.14159, 42, "s"), ("ab"):rep(3), #"h\x65llo\n")
local ok, err = pcall(function() error({code = 7}) end)
print(ok, type(err), err.code, string.format("%q", "a\"b"))
local s = "k1=v1;k2=v2"
for k, v in s:gmatch("(%w+)=(%w+)") do io_out = (io_out or "") .. k .. v end
print(io_out, s:find("v2"), s:sub(-2), s:upper(), string.byte("A"), string.char(72, 105))
local words = {"pear", "apple", "fig"}
table.sort(words, function(x, y) return #x < #y end)
print(table.concat(words, " "), table.unpack({1, 2, 3}))
