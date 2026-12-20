--!strict
-- RePort runtime/2d: renders a tile game on a single XY plane with a fixed side camera.
-- Coordinate convention: game Y grows downward, Roblox Y grows upward -> studY = -gameY.
-- The game stays 2D: everything lives at Z = 0 and the camera never rotates.
local Renderer2D = {}

export type Config = { studsPerTile: number, unitsPerTile: number, levelTiles: { number }, boxUnits: { number } }

function Renderer2D.new(cfg: Config, isSolid: (number, number) -> number | boolean)
	local S = cfg.studsPerTile
	local scale = S / cfg.unitsPerTile
	local folder = Instance.new("Folder")
	folder.Name = "RePort2D"

	local function makePart(name: string, size: Vector3, color: Color3): Part
		local p = Instance.new("Part")
		p.Name = name
		p.Anchored = true
		p.CanCollide = false -- collisions are owned by the ported simulation, not Roblox physics
		p.Size = size
		p.Color = color
		p.Material = Enum.Material.SmoothPlastic
		p.TopSurface = Enum.SurfaceType.Smooth
		p.BottomSurface = Enum.SurfaceType.Smooth
		p.Parent = folder
		return p
	end

	for ty = 0, cfg.levelTiles[2] - 1 do
		for tx = 0, cfg.levelTiles[1] - 1 do
			local v = isSolid(tx, ty)
			if v == true or (type(v) == "number" and v ~= 0) then -- C-subset ports return 0/1, typed languages booleans
				local p = makePart(`Tile_{tx}_{ty}`, Vector3.new(S, S, S), Color3.fromRGB(92, 64, 51))
				p.Position = Vector3.new((tx + 0.5) * S, -(ty + 0.5) * S, 0)
			end
		end
	end

	local w, h = cfg.boxUnits[1] * scale, cfg.boxUnits[2] * scale
	local player = makePart("Player", Vector3.new(w, h, S * 0.75), Color3.fromRGB(230, 80, 60))
	folder.Parent = workspace

	local camera = workspace.CurrentCamera
	camera.CameraType = Enum.CameraType.Scriptable
	camera.FieldOfView = 30

	local self = {}
	-- x, y: top-left of the player box in game units
	function self.draw(x: number, y: number)
		local center = Vector3.new(x * scale + w / 2, -(y * scale + h / 2), 0)
		player.Position = center
		camera = workspace.CurrentCamera or camera
		-- keep at least the 16:9 horizontal slice on narrower (portrait) viewports
		local vp = camera.ViewportSize
		local k = math.max(1, (16 / 9) / math.max(vp.X / math.max(vp.Y, 1), 0.1))
		camera.CFrame = CFrame.lookAt(center + Vector3.new(0, 0, 90 * k), center)
	end
	function self.addMarker(tx: number, ty: number, color: Color3): Part
		local p = makePart("Marker", Vector3.new(S / 2, S / 2, S / 2), color)
		p.Position = Vector3.new((tx + 0.5) * S, -(ty + 0.5) * S, 0)
		return p
	end
	function self.destroy()
		folder:Destroy()
		camera.CameraType = Enum.CameraType.Custom
	end
	return self
end

return Renderer2D
