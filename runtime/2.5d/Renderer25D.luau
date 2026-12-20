--!strict
-- RePort runtime/2.5d (Roblox-bound): 3D Parts placed on depth lanes, viewed by a side camera whose
-- orientation is fixed at creation. The camera only translates, so gameplay never turns into free 3D.
local Renderer25D = {}

type Plane = { toWorld: (self: any, x: number, y: number, lane: number) -> (number, number, number) }
export type CameraConfig = { distance: number, height: number, fieldOfView: number? }

function Renderer25D.new(plane: Plane, camCfg: CameraConfig)
	local folder = Instance.new("Folder")
	folder.Name = "RePort25D"
	folder.Parent = workspace

	local camera = workspace.CurrentCamera
	camera.CameraType = Enum.CameraType.Scriptable
	camera.FieldOfView = camCfg.fieldOfView or 40
	local offset = Vector3.new(0, camCfg.height, camCfg.distance)
	local rotation = CFrame.lookAt(offset, Vector3.zero).Rotation

	local self = {}
	self.folder = folder
	function self.destroy()
		folder:Destroy()
		camera.CameraType = Enum.CameraType.Custom
	end
	function self.addPart(name: string, size: Vector3, color: Color3): Part
		local p = Instance.new("Part")
		p.Name = name
		p.Anchored = true
		p.CanCollide = false -- collisions are owned by the ported simulation
		p.Size = size
		p.Color = color
		p.Material = Enum.Material.SmoothPlastic
		p.Parent = folder
		return p
	end
	-- x, y: entity position in game units; z overrides the lane depth during animated lane changes
	function self.place(part: BasePart, x: number, y: number, lane: number, z: number?)
		local wx, wy, wz = plane:toWorld(x, y, lane)
		part.Position = Vector3.new(wx, wy, z or wz)
	end
	function self.focus(x: number, y: number, lane: number)
		local wx, wy, wz = plane:toWorld(x, y, lane)
		camera.CFrame = CFrame.new(Vector3.new(wx, wy, wz) + offset) * rotation
	end
	return self
end

return Renderer25D
