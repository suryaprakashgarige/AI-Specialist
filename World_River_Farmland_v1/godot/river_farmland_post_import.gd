@tool
extends EditorScenePostImport
## SYNC-PILOT Godot 4.8 Forward+ post-import fixups for World_River_Farmland_v1.glb
## Attach in Import Dock -> Import Script -> Path: res://.../river_farmland_post_import.gd

func _post_import(scene: Node) -> Object:
	_process_node(scene)
	return scene

func _process_node(node: Node) -> void:
	if node is MeshInstance3D:
		var n := node.name
		# 1) Disable shadow casting on ground-hugging decals (zero CSM shadow acne at 3,000 m!)
		if n == "Farmland_Parcels" or n == "River_Banks" or n.begins_with("Water_"):
			node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if n == "Lights_Bridge_LEDs":
			node.gi_mode = GeometryInstance3D.GI_MODE_DISABLED

		# 2) Ensure Vertex Color ALBEDO multiplication is active on Farmland & Bridge Concrete
		if node.mesh != null:
			for s in range(node.mesh.get_surface_count()):
				var mat := node.mesh.surface_get_material(s)
				if mat is BaseMaterial3D:
					if mat.resource_name in ["Mat_Farmland_Crops", "Mat_Bridge_Concrete"]:
						mat.vertex_color_use_as_albedo = true
						mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
					elif mat.resource_name == "Mat_River_Bank":
						mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC

	for child in node.get_children():
		_process_node(child)
