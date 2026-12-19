extends MeshInstance3D
# Moving platform: ping-pongs between two points with Vector3.move_toward, signals every arrival. Original (CC0-1.0).

signal arrived(trips)

@export var point_a := Vector3(-3.0, 0.25, -2.0)
@export var point_b := Vector3(3.0, 1.25, -2.0)
@export var speed := 1.5

var going_to_b := true
var trips: int = 0


func _ready() -> void:
	position = point_a


func _physics_process(delta: float) -> void:
	var target := point_b if going_to_b else point_a
	position = position.move_toward(target, speed * delta)
	if position.is_equal_approx(target):
		going_to_b = not going_to_b
		trips += 1
		arrived.emit(trips)
