@tool
extends EditorScenePostImport
## SYNC-PILOT Godot 4.8 Forward+ post-import fixups for World_Approaches_EW_v1.glb
## Attach in Import Dock -> Import Script -> Path: res://.../approaches_ew_post_import.gd

func _post_import(scene: Node) -> Object:
	_process_node(scene)
	return scene

func _process_node(node: Node) -> void:
	if node is MeshInstance3D:
		var n := node.name
		# 1) Disable CSM shadow casting on 4-5 cm road slabs to prevent shadow acne at 3,000 ft
		if n.ends_with("_asphalt"):
			node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

		# 2) Forward+ transparency & mipmap crispness fixes
		if node.mesh != null:
			for s in range(node.mesh.get_surface_count()):
				var mat := node.mesh.surface_get_material(s)
				if mat is BaseMaterial3D:
					if mat.resource_name == "Mat_Water_Glass":
						mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_DEPTH_PRE_PASS
					elif mat.resource_name == "Lights_Approach_Windows":
						mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
						mat.alpha_scissor_threshold = 0.5
					elif mat.resource_name in ["Lights_Aviation_Red", "Lights_Stadium_Ring", "Lights_Road_LEDs"]:
						node.gi_mode = GeometryInstance3D.GI_MODE_DISABLED

	for child in node.get_children():
		_process_node(child)
