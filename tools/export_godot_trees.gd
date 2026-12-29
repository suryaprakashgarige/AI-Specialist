extends SceneTree

func _init() -> void:
	var enhancer_scr := load("res://scripts/world_enhancer.gd")
	var enhancer: WorldEnhancer = enhancer_scr.new()
	root.add_child(enhancer)
	if enhancer.sh_grass == null:
		enhancer._ready()

	for aid in ["modern_airport_v2", "intl_hub_v1"]:
		var is_hub: bool = (aid == "intl_hub_v1")
		var dummy := Node3D.new()
		enhancer.enhance_airport(dummy, aid)
		var trees: Array = enhancer.tree_colliders.duplicate(true)
		var out_path := "res://../shared/world_colliders/%s_trees.json" % aid
		var f := FileAccess.open(out_path, FileAccess.WRITE)
		if f == null:
			push_error("Failed to open %s" % out_path)
			quit(1)
			return
		f.store_string(JSON.stringify({"airportId": aid, "isHub": is_hub, "trees": trees}))
		f.close()
		print("EXPORTED_TREES %s count=%d sample=%s" % [aid, trees.size(), str(trees.slice(0, 3))])
		dummy.free()
	enhancer.queue_free()
	quit(0)
