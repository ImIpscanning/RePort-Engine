--!strict
-- RePort runtime/common (Roblox-bound): plays Sounds by logical name through a Resources registry.
-- A missing asset id is not fatal: the game keeps running silently and warns once per name.
local Audio = {}

type Registry = { tryGet: (self: any, name: string) -> string? }
export type Options = { volume: number?, looped: boolean?, playbackSpeed: number? }

function Audio.new(resources: Registry, parent: Instance?)
	local folder = Instance.new("Folder")
	folder.Name = "RePortAudio"
	folder.Parent = parent or game:GetService("SoundService")
	local sounds: { [string]: Sound } = {}
	local warned: { [string]: boolean } = {}

	local self = {}
	function self.play(name: string, opts: Options?): Sound?
		local id = resources:tryGet(name)
		if not id then
			if not warned[name] then
				warned[name] = true
				warn(`RePort Audio: no asset id for '{name}', skipping playback`)
			end
			return nil
		end
		local o0: Options = opts or {}
		local sound = sounds[name]
		if sound and sound.IsPlaying and not o0.looped then
			-- overlapping one-shot: play a clone that removes itself when done
			local c = sound:Clone()
			c.Volume = o0.volume or 0.5
			c.PlaybackSpeed = o0.playbackSpeed or 1
			c.Parent = folder
			c.Ended:Once(function() c:Destroy() end)
			c:Play()
			return c
		end
		if not sound then
			local s = Instance.new("Sound")
			s.Name = name
			s.SoundId = id
			s.Parent = folder
			sounds[name] = s
			sound = s
		end
		local o: Options = opts or {}
		sound.Volume = o.volume or 0.5
		sound.Looped = o.looped or false
		sound.PlaybackSpeed = o.playbackSpeed or 1
		sound:Play()
		return sound
	end
	function self.stop(name: string)
		local sound = sounds[name]
		if sound then
			sound:Stop()
		end
	end
	function self.stopAll()
		for _, sound in folder:GetChildren() do
			if sound:IsA("Sound") then sound:Stop() end
		end
	end
	function self.destroy() -- call before a restart so looped sounds and the folder do not leak
		self.stopAll()
		folder:Destroy()
		table.clear(sounds)
	end
	return self
end

return Audio
