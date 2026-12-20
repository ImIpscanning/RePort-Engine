--!strict
-- RePort runtime/common: scene stack. push keeps the scene below alive (paused, no exit call);
-- pop and replace exit the top scene.
local Scene = {}

export type SceneDef = {
	name: string,
	enter: ((params: any?) -> ())?,
	exit: (() -> ())?,
	update: ((dt: number) -> ())?,
	pause: (() -> ())?,
	resume: (() -> ())?,
}
export type Stack = {
	scenes: { SceneDef },
	push: (self: Stack, scene: SceneDef, params: any?) -> (),
	pop: (self: Stack) -> SceneDef?,
	replace: (self: Stack, scene: SceneDef, params: any?) -> (),
	top: (self: Stack) -> SceneDef?,
	update: (self: Stack, dt: number) -> (),
	clear: (self: Stack) -> (),
}

local function push(self: Stack, scene: SceneDef, params: any?)
	local below = self.scenes[#self.scenes]
	if below and below.pause then below.pause() end
	table.insert(self.scenes, scene)
	if scene.enter then
		local ok, err = pcall(scene.enter, params)
		if not ok then
			table.remove(self.scenes) -- a scene whose enter failed is not left half-initialised on the stack
			if below and below.resume then below.resume() end
			error(`Scene '{scene.name}' enter failed: {err}`, 2)
		end
	end
end

local function pop(self: Stack): SceneDef?
	local scene = table.remove(self.scenes)
	if scene and scene.exit then
		scene.exit()
	end
	local revealed = self.scenes[#self.scenes]
	if scene and revealed and revealed.resume then revealed.resume() end
	return scene
end

local function replace(self: Stack, scene: SceneDef, params: any?)
	self:pop()
	self:push(scene, params)
end

local function top(self: Stack): SceneDef?
	return self.scenes[#self.scenes]
end

local function update(self: Stack, dt: number)
	local scene = self:top()
	if scene and scene.update then
		scene.update(dt)
	end
end

function Scene.new(): Stack
	return {
		scenes = {}, push = push, pop = pop, replace = replace, top = top, update = update,
		clear = function(s: Stack)
			while #s.scenes > 0 do
				local sc = table.remove(s.scenes)
				if sc and sc.exit then sc.exit() end
			end
		end,
	}
end

return Scene
