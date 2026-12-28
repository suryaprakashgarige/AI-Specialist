@tool
extends EditorScenePostImport
## SYNC-PILOT Godot 4.8 Forward+ post-import fixups for World_City_North_v1.glb
## Attach in Import Dock -> Import Script -> Path: res://.../city_north_post_import.gd

func _post_import(scene: Node) -> Object:
	_process_node(scene)
	return scene

func _process_node(node: Node) -> void:
	if node is MeshInstance3D:
		var n := node.name
		# 1) Prevent directional CSM shadow acne on 3-5 cm road/plaza slabs
		if n.ends_with("_asphalt") or n.ends_with("_plaza"):
			node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

		# 2) Fix Forward+ glass sorting & night window edges
		if node.mesh != null:
			for s in range(node.mesh.get_surface_count()):
				var mat := node.mesh.surface_get_material(s)
				if mat is BaseMaterial3D:
					if mat.resource_name == "Mat_Tower_Facade_Glass":
						mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_DEPTH_PRE_PASS
					elif mat.resource_name == "Lights_Tower_Windows":
						mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
						mat.alpha_scissor_threshold = 0.5
					elif mat.resource_name == "Lights_Aviation_Red":
						# Keep beacons crisp at 3+ km runway distance
						node.gi_mode = GeometryInstance3D.GI_MODE_DISABLED

	for child in node.get_children():
		_process_node(child)
