@tool
extends EditorScenePostImport
## SYNC-PILOT Godot 4.8 Forward+ post-import fixups for World_GSE_Kit_v1.glb
## Attach in Import Dock -> Import Script -> Path: res://.../gse_kit_post_import.gd

func _post_import(scene: Node) -> Object:
	_process_node(scene)
	return scene

func _process_node(node: Node) -> void:
	if node is MeshInstance3D and node.mesh != null:
		for s in range(node.mesh.get_surface_count()):
			var mat := node.mesh.surface_get_material(s)
			if mat is BaseMaterial3D:
				if mat.resource_name == "Mat_Vehicle_Glass":
					# Eliminate Forward+ transparent glass depth sorting glitches
					mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_DEPTH_PRE_PASS
				elif mat.resource_name in ["Mat_GSE_Livery", "Mat_Bare_Metal", "Mat_Rubber_Tire"]:
					mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	for child in node.get_children():
		_process_node(child)
