--!strict
-- RePort runtime/common: frame-based animation clips. frameAt is pure so the same time always
-- yields the same frame on every client and in equivalence traces.
local Animation = {}

export type Mode = "loop" | "once" | "pingpong"
export type ClipSpec = { frames: { any }, fps: number?, durations: { number }?, mode: Mode? }
export type Clip = { frames: { any }, mode: Mode, sequence: { number }, ends: { number }, total: number }

function Animation.clip(spec: ClipSpec): Clip
	local n = #spec.frames
	if n == 0 then
		error("Animation: clip needs at least one frame", 2)
	end
	local durations: { number } = {}
	for i = 1, n do
		local d = if spec.durations then spec.durations[i] elseif spec.fps then 1 / spec.fps else nil
		if not d or d <= 0 then
			error(`Animation: frame {i} needs a positive duration (give fps or durations)`, 2)
		end
		durations[i] = d
	end
	local mode: Mode = spec.mode or "loop"
	-- pingpong plays 1..n then n-1..2 so the end frames are not shown twice in a row
	local sequence = {}
	for i = 1, n do
		table.insert(sequence, i)
	end
	if mode == "pingpong" then
		for i = n - 1, 2, -1 do
			table.insert(sequence, i)
		end
	end
	local ends, acc = {}, 0
	for k, i in sequence do
		acc += durations[i]
		ends[k] = acc
	end
	return { frames = spec.frames, mode = mode, sequence = sequence, ends = ends, total = acc }
end

-- Returns the frame value and its 1-based index into clip.frames.
function Animation.frameAt(clip: Clip, t: number): (any, number)
	local seq = clip.sequence
	if t <= 0 then
		return clip.frames[seq[1]], seq[1]
	end
	if clip.mode == "once" then
		if t >= clip.total then
			return clip.frames[seq[#seq]], seq[#seq]
		end
	else
		t = t % clip.total
	end
	-- epsilon keeps exact boundaries (e.g. t = 1/12 at 12 fps) on the next frame despite float sums
	for k, e in clip.ends do
		if t + 1e-9 < e then
			return clip.frames[seq[k]], seq[k]
		end
	end
	return clip.frames[seq[1]], seq[1]
end

return Animation
