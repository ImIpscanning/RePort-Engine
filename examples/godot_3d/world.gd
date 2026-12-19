extends Node3D
# Scene root: listens to the platform (connected in code), keeps time, trace accessors. Original (CC0-1.0).

var arrivals: int = 0
var last_trip: int = 0
var ride_frames: int = 0
var t := 0.0

@onready var ball: Node3D = $Ball
@onready var platform: Node3D = $Platform


func _ready() -> void:
	platform.arrived.connect(_on_arrived)


func _physics_process(delta: float) -> void:
	t += delta


func _process(_delta: float) -> void:
	if ball.riding:
		ride_frames += 1


func _on_arrived(trips: int) -> void:
	arrivals += 1
	last_trip = trips


func get_bx() -> float:
	return ball.position.x


func get_by() -> float:
	return ball.position.y


func get_bz() -> float:
	return ball.position.z


func get_px() -> float:
	return platform.position.x


func get_py() -> float:
	return platform.position.y


func get_dist() -> float:
	return ball.position.distance_to(platform.position)


func get_arrivals() -> int:
	return arrivals


func get_ride_frames() -> int:
	return ride_frames


func get_boosts() -> int:
	return ball.boost_frames


func get_t() -> float:
	return t
