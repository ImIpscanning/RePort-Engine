extends MeshInstance3D
# Player ball: input actions -> acceleration (Vector3 math), damping, speed cap, rides the platform. Original (CC0-1.0).

const ACCEL := 14.0
const MAX_SPEED := 5.0
const DAMP := 0.12
const PAD_RADIUS := 1.5

var velocity := Vector3.ZERO
var boost_frames: int = 0
var riding := false

@onready var platform: Node3D = get_node("../Platform")


func _physics_process(delta: float) -> void:
	var input := Vector3(Input.get_axis("ui_left", "ui_right"), 0.0, 0.0)
	if Input.is_action_pressed("ui_accept"):
		input.z = -1.0
		boost_frames += 1
	if input.length_squared() > 0.0:
		velocity += input.normalized() * ACCEL * delta
	else:
		velocity = velocity.lerp(Vector3.ZERO, DAMP)
	if velocity.length() > MAX_SPEED:
		velocity = velocity.normalized() * MAX_SPEED
	position += velocity * delta
	var flat := Vector3(position.x, 0.0, position.z)
	var pad := Vector3(platform.position.x, 0.0, platform.position.z)
	riding = flat.distance_to(pad) < PAD_RADIUS
	if riding:
		position.y = platform.position.y + 0.75
	else:
		position.y = move_toward(position.y, 0.5, 4.0 * delta)
	position.x = clamp(position.x, -8.0, 8.0)
	position.z = clamp(position.z, -8.0, 8.0)
