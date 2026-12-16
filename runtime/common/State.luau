--!strict
-- RePort runtime/common: finite state machine. Every transition is appended to `history` so
-- equivalence traces can compare state sequences against the source game.
local State = {}

export type StateDef = {
	enter: ((ctx: any, from: string?) -> ())?,
	exit: ((ctx: any, to: string) -> ())?,
	-- Returning a state name requests a transition after the update.
	update: ((ctx: any, dt: number) -> string?)?,
	-- Allowed targets; nil means any state.
	to: { string }?,
}
export type Transition = { from: string?, to: string, frame: number }
export type Machine = {
	states: { [string]: StateDef },
	current: string,
	ctx: any,
	frame: number,
	history: { Transition },
	transition: (self: Machine, to: string) -> (),
	update: (self: Machine, dt: number) -> (),
}

local function enterState(self: Machine, from: string?, to: string)
	local def = self.states[to]
	if not def then
		error(`State: unknown state '{to}'`, 3)
	end
	self.current = to
	table.insert(self.history, { from = from, to = to, frame = self.frame })
	if def.enter then
		def.enter(self.ctx, from)
	end
end

local function transition(self: Machine, to: string)
	local from = self.current
	local def = self.states[from]
	if def.to and not table.find(def.to, to) then
		error(`State: transition '{from}' -> '{to}' not allowed`, 2)
	end
	if not self.states[to] then
		error(`State: unknown state '{to}'`, 2)
	end
	if def.exit then
		def.exit(self.ctx, to)
	end
	enterState(self, from, to)
end

local function update(self: Machine, dt: number)
	self.frame += 1
	local def = self.states[self.current]
	if def.update then
		local nextState = def.update(self.ctx, dt)
		if nextState and nextState ~= self.current then
			self:transition(nextState)
		end
	end
end

function State.new(states: { [string]: StateDef }, initial: string, ctx: any?): Machine
	local m: Machine = {
		states = states,
		current = initial,
		ctx = ctx,
		frame = 0,
		history = {},
		transition = transition,
		update = update,
	}
	enterState(m, nil, initial)
	return m
end

return State
