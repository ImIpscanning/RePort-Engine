extends Node2D
# Side-view player: input actions -> velocity -> position, flat floor, single jump. Original (CC0-1.0).

const SPEED := 90.0
const GRAVITY := 600.0
const JUMP := -260.0
const FLOOR_Y := 160.0
const RIGHT_EDGE := 320.0

var velocity := Vector2.ZERO
var on_floor := true
var jumps: int = 0


func _physics_process(delta: float) -> void:
	var dir := Input.get_axis("ui_left", "ui_right")
	velocity.x = dir * SPEED
	if on_floor and Input.is_action_pressed("ui_accept"):
		velocity.y = JUMP
		on_floor = false
		jumps += 1
	velocity.y += GRAVITY * delta
	position += velocity * delta
	if position.y >= FLOOR_Y:
		position.y = FLOOR_Y
		velocity.y = 0.0
		on_floor = true
	position.x = clamp(position.x, 0.0, RIGHT_EDGE)
