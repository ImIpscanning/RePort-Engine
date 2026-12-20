--!strict
-- RePort runtime/common: asset registry. Manifest maps logical names to Roblox asset ids; `false`
-- (or "") marks an asset that is known but not uploaded yet, since Luau tables cannot store nil.
local Resources = {}

export type Manifest = { [string]: string | number | boolean }
export type Registry = {
	ids: { [string]: string | number | boolean },
	has: (self: Registry, name: string) -> boolean,
	tryGet: (self: Registry, name: string) -> string?,
	get: (self: Registry, name: string) -> string,
}

local function tryGet(self: Registry, name: string): string?
	local id = self.ids[name]
	if type(id) == "number" then
		return `rbxassetid://{id}`
	elseif type(id) == "string" and id ~= "" then
		return if string.find(id, "^%d+$") then `rbxassetid://{id}` else id
	end
	return nil
end

local function get(self: Registry, name: string): string
	local id = tryGet(self, name)
	if id then
		return id
	end
	if self.ids[name] == nil then
		error(`Resources: unknown asset '{name}' (not in the asset manifest)`, 2)
	end
	error(`Resources: asset '{name}' has no Roblox id yet (upload it and fill the manifest)`, 2)
end

function Resources.new(manifest: Manifest): Registry
	return {
		ids = table.clone(manifest), -- callers mutating their table later must not change the registry
		has = function(self: Registry, name: string): boolean
			return tryGet(self, name) ~= nil
		end,
		tryGet = tryGet,
		get = get,
	}
end

return Resources
