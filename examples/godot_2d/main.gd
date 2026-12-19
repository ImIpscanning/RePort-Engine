extends Node2D
# Scene root: score from the coins' signal (connected in main.tscn), HUD text, trace accessors. Original (CC0-1.0).

enum Phase {PLAYING, CLEARED}

var score: int = 0
var picked: int = 0
var frame: int = 0
var phase: int = Phase.PLAYING

@onready var player: Node2D = $Player
@onready var hud: Label = $HUD


func _ready() -> void:
	hud.text = "Score: 0"


func _process(_delta: float) -> void:
	frame += 1
	match phase:
		Phase.PLAYING:
			if picked == 3:
				phase = Phase.CLEARED
				hud.text = "Cleared! Score: %d" % score
		Phase.CLEARED:
			pass


func _on_coin_collected(value: int) -> void:
	picked += 1
	score += value * picked
	hud.text = "Score: %d" % score


func get_x() -> float:
	return player.position.x


func get_y() -> float:
	return player.position.y


func get_vy() -> float:
	return player.velocity.y


func get_score() -> int:
	return score


func get_coins_left() -> int:
	return $Coins.get_child_count()


func get_frame() -> int:
	return frame


func get_jumps() -> int:
	return player.jumps


func get_phase() -> int:
	return phase


func get_hud_len() -> int:
	return hud.text.length()
