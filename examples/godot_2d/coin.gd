extends Node2D
# Collectible: emits `collected(value)` once when the player gets close, then frees itself. Original (CC0-1.0).

signal collected(value)

const RADIUS := 12.0

@export var value: int = 10
var taken := false


func _physics_process(_delta: float) -> void:
	if taken:
		return
	var player: Node2D = get_node("../../Player")
	if global_position.distance_to(player.global_position) < RADIUS:
		taken = true
		collected.emit(value)
		queue_free()
