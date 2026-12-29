"""
verify_build.py - Pre-flight AST syntax, Blender 5.0-5.3+ API hygiene,
hardcoded-path, bmesh-free, PARAMS-single-source, and glTF material verifier.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if HERE.name == "scripts":
    HERE = HERE.parent  # lint the project, not just this folder

BANNED_PATTERNS = [
    (r"\.use_auto_smooth\b", "Removed in Blender 4.1+ (use smooth shading + bevels/creases)"),
    (r"\.auto_smooth_angle\b", "Removed in Blender 4.1+"),
    (r"\.calc_normals_split\s*\(", "Removed in Blender 4.1+"),
    (r"\bBLENDER_EEVEE_NEXT\b", "Removed in Blender 5.0+ (use 'BLENDER_EEVEE')"),
    (r"\.solver\s*=\s*['\"]FAST['\"]", "Boolean solver 'FAST' renamed to 'FLOAT' in Blender 5.0+"),
    (r"\bimport\s+bgl\b|\bfrom\s+bgl\b", "Removed in Blender 5.0+ (use gpu module)"),
    (r"\baction\.(fcurves|groups)\b", "Legacy Action API removed in Blender 5.0+ (use channelbags)"),
    (r"\bscene\.node_tree\b", "Replaced by scene.compositing_node_group in Blender 5.x"),
    (r"\.cycles_visibility\b", "Removed in Blender 3.0+ (use obj.visible_camera / visible_shadow)"),
    (r"bpy\.context\.copy\s*\(", "Removed in Blender 4.0+ (use bpy.context.temp_override)"),
    (r"\.inputs\[\s*['\"](Specular|Clearcoat|Clearcoat Roughness|Emission|Subsurface Color)['\"]\s*\]", "Principled BSDF 3.x socket name (use v2 names)"),
    (r"[A-Za-z]:\\\\Users\\\\|[A-Za-z]:/Users/|/home/[A-Za-z0-9_.-]+/|/Users/[A-Za-z0-9_.-]+/", "Hardcoded user path (use Path(__file__).resolve().parent)"),
]


def verify_all() -> bool:
    py_files = sorted(p for p in HERE.rglob("*.py") if p.name != "verify_build.py")
    errors: list[str] = []
    warnings: list[str] = []

    for fp in py_files:
        src = fp.read_text(encoding="utf-8")
        try:
            tree = ast.parse(src, filename=fp.name)
        except SyntaxError as exc:
            errors.append(f"{fp.name}:{exc.lineno}: SyntaxError: {exc.msg}")
            continue

        for pat, reason in BANNED_PATTERNS:
            for m in re.finditer(pat, src):
                line = src[: m.start()].count("\n") + 1
                errors.append(f"{fp.name}:{line}: {reason}")

        if "bmesh.new()" in src and ".free()" not in src and "make_mesh_object" not in src and "finalize_bm" not in src:
            warnings.append(f"{fp.name}: bmesh.new() detected without visible .free() / finalize_bm()")

        if fp.name == "materials.py" and "ShaderNodeBump" in src:
            warnings.append("materials.py: ShaderNodeBump detected; prefer packed tangent-space NormalMap for GLB parity")

        if fp.name == "audit_pass1.py":
            imports_params = any(
                (isinstance(n, ast.ImportFrom) and n.module == "params")
                or (isinstance(n, ast.Import) and any(a.name == "params" for a in n.names))
                for n in ast.walk(tree)
            )
            if not imports_params:
                errors.append("audit_pass1.py: Must import PARAMS/helpers from params.py (zero duplicated constants)")

    for w in warnings:
        print(f"[WARN] {w}")
    for e in errors:
        print(f"[FAIL] {e}")

    print(f"[VERIFY] Checked {len(py_files)} Python files -> {len(errors)} errors, {len(warnings)} warnings")
    return len(errors) == 0


if __name__ == "__main__":
    sys.exit(0 if verify_all() else 1)
