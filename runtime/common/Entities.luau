--!strict
-- RePort runtime/common: minimal ECS. Ids are never reused and queries walk creation order, so
-- iteration order is identical on every run.
local Entities = {}

export type World = {
	nextId: number,
	order: { number },
	alive: { [number]: boolean },
	components: { [string]: { [number]: any } },
	create: (self: World) -> number,
	destroy: (self: World, id: number) -> (),
	add: (self: World, id: number, name: string, value: any) -> (),
	get: (self: World, id: number, name: string) -> any,
	remove: (self: World, id: number, name: string) -> (),
	query: (self: World, ...string) -> { number },
}

local function create(self: World): number
	self.nextId += 1
	local id = self.nextId
	self.alive[id] = true
	table.insert(self.order, id)
	return id
end

local function destroy(self: World, id: number)
	if not self.alive[id] then
		return
	end
	self.alive[id] = nil
	table.remove(self.order, table.find(self.order, id) :: number)
	for _, store in self.components do
		store[id] = nil
	end
end

local function add(self: World, id: number, name: string, value: any)
	if not self.alive[id] then
		error(`Entities: entity {id} does not exist`, 2)
	end
	local store = self.components[name]
	if not store then
		store = {}
		self.components[name] = store
	end
	store[id] = value
end

local function get(self: World, id: number, name: string): any
	local store = self.components[name]
	return store and store[id]
end

local function remove(self: World, id: number, name: string)
	local store = self.components[name]
	if store then
		store[id] = nil
	end
end

local function query(self: World, ...: string): { number }
	local names = { ... }
	local out = {}
	for _, id in self.order do
		local ok = true
		for _, name in names do
			local store = self.components[name]
			if not store or store[id] == nil then
				ok = false
				break
			end
		end
		if ok then
			table.insert(out, id)
		end
	end
	return out
end

function Entities.new(): World
	return {
		nextId = 0,
		order = {},
		alive = {},
		components = {},
		create = create,
		destroy = destroy,
		add = add,
		get = get,
		remove = remove,
		query = query,
	}
end

return Entities
