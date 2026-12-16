--!strict
-- RePort runtime/common: action map. `resolve` is pure (keys are opaque values, Enum.KeyCode in Roblox)
-- so input handling can be tested and replayed without UserInputService.
local Input = {}

export type ActionMap = { [string]: { any } }

function Input.resolve(map: ActionMap, isDown: (any) -> boolean): { [string]: boolean }
	local out = {}
	for action, keys in map do
		local down = false
		for _, key in keys do
			if isDown(key) then
				down = true
				break
			end
		end
		out[action] = down
	end
	return out
end

-- Roblox binding: pass game:GetService("UserInputService"). Kept as a parameter so this module stays pure.
function Input.keyReader(userInputService: any): (any) -> boolean
	return function(key: any): boolean
		return userInputService:IsKeyDown(key)
	end
end

return Input
