--!strict
-- RePort runtime/common: synchronous events. Handlers run in connection order so traces are reproducible.
local warnFn: (...any) -> () = (warn :: any) or print -- warn exists only inside Roblox; plain luau tests use print
local Events = {}

export type Connection = { connected: boolean, handler: (...any) -> (), disconnect: (self: Connection) -> () }
export type Event = {
	connections: { Connection },
	connect: (self: Event, handler: (...any) -> ()) -> Connection,
	fire: (self: Event, ...any) -> (),
	disconnectAll: (self: Event) -> (),
}

local function connect(self: Event, handler: (...any) -> ()): Connection
	local conn: Connection
	conn = {
		connected = true,
		handler = handler,
		disconnect = function(c: Connection)
			if not c.connected then
				return
			end
			c.connected = false
			local i = table.find(self.connections, c)
			if i then
				table.remove(self.connections, i)
			end
		end,
	}
	table.insert(self.connections, conn)
	return conn
end

local function fire(self: Event, ...: any)
	-- Snapshot: handlers connected during fire wait for the next fire; disconnected ones are skipped now.
	for _, c in table.clone(self.connections) do
		if c.connected then
			local ok, err = pcall(c.handler, ...) -- one failing listener must not stop the others
			if not ok then warnFn(`Events: handler failed: {err}`) end
		end
	end
end

local function disconnectAll(self: Event)
	for _, c in self.connections do
		c.connected = false
	end
	table.clear(self.connections)
end

function Events.new(): Event
	return { connections = {}, connect = connect, fire = fire, disconnectAll = disconnectAll }
end

return Events
