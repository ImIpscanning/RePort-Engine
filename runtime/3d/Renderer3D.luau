--!strict
-- RePort runtime/3d (Roblox-bound): one Part or Model per entity id. Simulated entities are anchored
-- and non-colliding (the ported simulation owns them); native ones are left to Roblox physics.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Renderer3D = {}

export type Spec = { size: Vector3?, color: Color3?, model: string?, native: boolean? }

function Renderer3D.new(parent: Instance?)
	local folder = Instance.new("Folder")
	folder.Name = "RePort3D"
	folder.Parent = parent or workspace
	local instances: { [number]: PVInstance } = {}

	local function setPhysics(inst: Instance, native: boolean)
		local parts: { Instance } = if inst:IsA("BasePart") then { inst } else {}
		for _, d in inst:GetDescendants() do
			if d:IsA("BasePart") then
				table.insert(parts, d)
			end
		end
		for _, p in parts do
			local bp = p :: BasePart
			bp.Anchored = not native
			bp.CanCollide = native
		end
	end

	local self = {}
	function self.add(id: number, spec: Spec): PVInstance
		if instances[id] then self.remove(id) end -- re-adding an id must not leave the old instance rendering
		local inst: PVInstance
		if spec.model then
			local source = ReplicatedStorage:FindFirstChild(spec.model)
			if not source or not source:IsA("PVInstance") then
				error(`Renderer3D: no Model/Part named '{spec.model}' in ReplicatedStorage`, 2)
			end
			local clone = source:Clone()
			if not clone then error(`Renderer3D: '{spec.model}' is not Archivable and cannot be cloned`, 2) end
			inst = clone
		else
			local p = Instance.new("Part")
			p.Size = spec.size or Vector3.one
			p.Color = spec.color or Color3.fromRGB(200, 200, 200)
			p.Material = Enum.Material.SmoothPlastic
			inst = p
		end
		inst.Name = `Entity_{id}`
		setPhysics(inst, spec.native == true)
		inst.Parent = folder
		instances[id] = inst
		return inst
	end
	function self.place(id: number, cframe: CFrame)
		local inst = instances[id]
		if inst then
			inst:PivotTo(cframe)
		end
	end
	function self.remove(id: number)
		local inst = instances[id]
		if inst then
			inst:Destroy()
			instances[id] = nil
		end
	end
	function self.destroy()
		folder:Destroy()
		table.clear(instances)
	end
	return self
end

return Renderer3D
