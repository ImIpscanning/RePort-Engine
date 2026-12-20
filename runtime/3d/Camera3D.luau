--!strict
-- RePort runtime/3d (Roblox-bound): follow/orbit camera. Presentation only; it never feeds back into the simulation.
local Camera3D = {}

export type Config = { distance: number, yaw: number?, pitch: number?, smoothing: number?, minPitch: number?, maxPitch: number? }

function Camera3D.new(cfg: Config)
	local camera = workspace.CurrentCamera
	camera.CameraType = Enum.CameraType.Scriptable
	local yaw, pitch = cfg.yaw or 0, cfg.pitch or math.rad(-20)
	local minPitch, maxPitch = cfg.minPitch or math.rad(-80), cfg.maxPitch or math.rad(80)
	local smoothing = cfg.smoothing or 1
	local focus: Vector3? = nil

	local self = {}
	function self.orbit(dYaw: number, dPitch: number)
		yaw += dYaw
		pitch = math.clamp(pitch + dPitch, minPitch, maxPitch)
	end
	-- dt (seconds) makes smoothing frame-rate independent: `smoothing` is the blend per 1/60 s
	function self.update(target: Vector3, dt: number?)
		local current = focus
		local a = if dt then 1 - (1 - smoothing) ^ (dt * 60) else smoothing
		local f = if current then current:Lerp(target, a) else target
		focus = f
		local rot = CFrame.fromEulerAnglesYXZ(pitch, yaw, 0)
		camera = workspace.CurrentCamera or camera
		camera.CFrame = CFrame.new(f) * rot * CFrame.new(0, 0, cfg.distance)
	end
	function self.destroy()
		camera.CameraType = Enum.CameraType.Custom
	end
	return self
end

return Camera3D
