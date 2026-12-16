--!strict
-- RePort runtime/common: scene stack. push keeps the scene below alive (paused, no exit call);
-- pop and replace exit the top scene.
local Scene = {}

export type SceneDef = {
	name: string,
	enter: ((params: any?) -> ())?,
	exit: (() -> ())?,
	update: ((dt: number) -> ())?,
}
export type Stack = {
	scenes: { SceneDef },
	push: (self: Stack, scene: SceneDef, params: any?) -> (),
	pop: (self: Stack) -> SceneDef?,
	replace: (self: Stack, scene: SceneDef, params: any?) -> (),
	top: (self: Stack) -> SceneDef?,
	update: (self: Stack, dt: number) -> (),
}

local function push(self: Stack, scene: SceneDef, params: any?)
	table.insert(self.scenes, scene)
	if scene.enter then
		scene.enter(params)
	end
end

local function pop(self: Stack): SceneDef?
	local scene = table.remove(self.scenes)
	if scene and scene.exit then
		scene.exit()
	end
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
	return { scenes = {}, push = push, pop = pop, replace = replace, top = top, update = update }
end

return Scene
