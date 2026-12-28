@tool
extends EditorScenePostImport
## SYNC-PILOT Godot 4.8 Forward+ post-import fixups for Challenge_Strip_v1.glb
## Attach in Import Dock -> Import Script -> Path: res://.../challenge_strip_post_import.gd

func _post_import(scene: Node) -> Object:
	_process_node(scene)
	return scene

func _process_node(node: Node) -> void:
	if node is MeshInstance3D:
		var n := node.name
		# 1) Disable CSM shadow casting on ground-hugging runway/apron/ocean planes (zero shadow acne!)
		if n in ["Runway_09_27_Surface", "Apron_Concrete_And_Pads", "Water_Ocean_Coastal"]:
			node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if n.begins_with("Lights_"):
			node.gi_mode = GeometryInstance3D.GI_MODE_DISABLED

		if node.mesh != null:
			for s in range(node.mesh.get_surface_count()):
				var mat := node.mesh.surface_get_material(s)
				if mat is BaseMaterial3D:
					if mat.resource_name == "Mat_Cliff_Terrain":
						mat.vertex_color_use_as_albedo = true
						mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
					elif mat.resource_name == "Mat_Airfield_Glass":
						mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_DEPTH_PRE_PASS
					elif mat.resource_name in ["Mat_Runway_Asphalt", "Mat_Concrete_Apron", "Mat_Airfield_Structures"]:
						mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	for child in node.get_children():
		_process_node(child)
