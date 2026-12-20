--!strict
-- RePort runtime/common: frame-time statistics over a fixed-size ring buffer plus named counters.
local Diagnostics = {}

export type Stats = { avg: number, max: number, p95: number, count: number }
export type Diag = {
	size: number,
	samples: { number },
	head: number,
	counters: { [string]: number },
	record: (self: Diag, frameMs: number) -> (),
	stats: (self: Diag) -> Stats,
	increment: (self: Diag, name: string, by: number?) -> (),
	counter: (self: Diag, name: string) -> number,
	reset: (self: Diag) -> (),
}

local function record(self: Diag, frameMs: number)
	if frameMs ~= frameMs or frameMs == math.huge or frameMs == -math.huge then return end -- non-finite samples break sorting
	self.head = self.head % self.size + 1
	self.samples[self.head] = frameMs
end

local function stats(self: Diag): Stats
	local n = #self.samples
	if n == 0 then
		return { avg = 0, max = 0, p95 = 0, count = 0 }
	end
	local sorted = table.clone(self.samples)
	table.sort(sorted)
	local sum = 0
	for _, v in sorted do
		sum += v
	end
	-- nearest-rank percentile
	return { avg = sum / n, max = sorted[n], p95 = sorted[math.ceil(0.95 * n)], count = n }
end

local function increment(self: Diag, name: string, by: number?)
	self.counters[name] = (self.counters[name] or 0) + (by or 1)
end

local function counter(self: Diag, name: string): number
	return self.counters[name] or 0
end

function Diagnostics.new(size: number?): Diag
	return {
		size = math.max(1, math.floor(size or 120)),
		samples = {},
		head = 0,
		counters = {},
		record = record,
		stats = stats,
		increment = increment,
		counter = counter,
		reset = function(s: Diag)
			table.clear(s.samples); table.clear(s.counters); s.head = 0
		end,
	}
end

return Diagnostics
