"""Parse a .glb and fail on stripped materials, lost pivots or leaked studio nodes."""
import json
import struct
from pathlib import Path


def audit_glb_json(
    glb_path: Path,
    out_json_path: Path,
    hero_mat_names: tuple[str, ...] = (),
    transparent_mat_prefixes: tuple[str, ...] = ("Mat_Glass_", "Mat_Lens_"),
    required_pivots: tuple[str, ...] = (),
    expected_compression: str = "draco",
) -> dict:
    data = glb_path.read_bytes()
    magic, version, total_len = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and version == 2, f"Invalid GLB header: {magic} v{version}"
    chunk_len, chunk_type = struct.unpack_from("<II", data, 12)
    assert chunk_type == 0x4E4F534A, "First chunk is not JSON"
    j = json.loads(data[20 : 20 + chunk_len].decode("utf-8"))

    mats = j.get("materials", [])
    nodes = j.get("nodes", [])
    meshes = j.get("meshes", [])
    exts_used = set(j.get("extensionsUsed", []))
    issues: list[str] = []

    node_names = {str(n.get("name", "")) for n in nodes}
    leaked_studio = sorted(n for n in node_names if n.startswith("Studio_"))
    if leaked_studio:
        issues.append(f"Studio nodes leaked into GLB: {leaked_studio}")

    missing_pivots = [p for p in required_pivots if p not in node_names]
    if missing_pivots:
        issues.append(f"Rig pivots missing in GLB nodes: {missing_pivots}")

    if expected_compression == "draco" and "KHR_draco_mesh_compression" not in exts_used:
        issues.append("Expected KHR_draco_mesh_compression extension not found")
    elif expected_compression == "meshopt" and not ({"EXT_meshopt_compression", "KHR_meshopt_compression"} & exts_used):
        issues.append("Expected meshopt compression extension not found")

    for m in mats:
        mname = m.get("name", "")
        pbr = m.get("pbrMetallicRoughness", {})
        bcf = pbr.get("baseColorFactor", [1.0, 1.0, 1.0, 1.0])
        if mname in hero_mat_names:
            if "baseColorTexture" not in pbr and all(abs(c - 0.8) < 0.02 for c in bcf[:3]):
                issues.append(f"{mname} exported as default 0.8 grey (procedural Base Color stripped)")
        if any(mname.startswith(pref) for pref in transparent_mat_prefixes):
            if m.get("alphaMode", "OPAQUE") != "BLEND" and "KHR_materials_transmission" not in m.get("extensions", {}):
                issues.append(f"{mname} exported as OPAQUE (procedural Alpha stripped)")

    missing_uvs = 0
    for mesh in meshes:
        for prim in mesh.get("primitives", []):
            mat_idx = prim.get("material")
            if mat_idx is not None and mat_idx < len(mats):
                m = mats[mat_idx]
                pbr = m.get("pbrMetallicRoughness", {})
                if ("baseColorTexture" in pbr or "normalTexture" in m) and "TEXCOORD_0" not in prim.get("attributes", {}):
                    missing_uvs += 1
    if missing_uvs:
        issues.append(f"{missing_uvs} textured mesh primitives missing TEXCOORD_0 UVs")

    report = {
        "file_mb": round(total_len / (1024 * 1024), 2),
        "images": len(j.get("images", [])),
        "textures": len(j.get("textures", [])),
        "materials": len(mats),
        "meshes": len(meshes),
        "nodes": len(nodes),
        "extensions_used": sorted(exts_used),
        "issues": issues,
        "pass": len(issues) == 0 and len(meshes) > 0,
    }
    out_json_path.parent.mkdir(parents=True, exist_ok=True)
    out_json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[GLB AUDIT] {json.dumps(report, indent=2)}")
    return report
