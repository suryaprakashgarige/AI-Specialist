"""
verify_build.py - Pre-flight AST syntax, Blender 5.x API hygiene,
hardcoded-path, bmesh-free, and glTF material safety verifier.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

BANNED_PATTERNS = [
    (r"\.use_auto_smooth\b", "Removed in Blender 4.1+ (use smooth shading + bevels/creases)"),
    (r"\.auto_smooth_angle\b", "Removed in Blender 4.1+"),
    (r"\.calc_normals_split\s*\(", "Removed in Blender 4.1+"),
    (r"\bimport\s+bgl\b|\bfrom\s+bgl\b", "Removed in Blender 5.x"),
    (r"bpy\.context\.copy\s*\(", "Removed in Blender 4.0+ (use bpy.context.temp_override)"),
    (r"\.inputs\[\s*['\"](Specular|Clearcoat|Clearcoat Roughness|Emission)['\"]\s*\]", "Principled BSDF 3.x socket name (use v2 names)"),
    (r"[A-Za-z]:\\\\Users\\\\|[A-Za-z]:/Users/", "Hardcoded Windows user path (use Path(__file__).resolve().parent or env var)"),
]


def verify_all() -> bool:
    py_files = sorted(p for p in HERE.glob("*.py") if p.name != "verify_build.py")
    errors: list[str] = []
    warnings: list[str] = []

    for fp in py_files:
        src = fp.read_text(encoding="utf-8")
        try:
            ast.parse(src, filename=fp.name)
        except SyntaxError as exc:
            errors.append(f"{fp.name}:{exc.lineno}: SyntaxError: {exc.msg}")
            continue

        for pat, reason in BANNED_PATTERNS:
            for m in re.finditer(pat, src):
                line = src[: m.start()].count("\n") + 1
                errors.append(f"{fp.name}:{line}: {reason}")

        if "bmesh.new()" in src and ".free()" not in src and "finalize_bm" not in src:
            errors.append(f"{fp.name}: bmesh.new() detected without .free() or finalize_bm()")

        if fp.name == "materials.py":
            if "ShaderNodeBump" in src:
                warnings.append("materials.py: ShaderNodeBump detected; prefer packed tangent-space NormalMap")
            for unsafe in ("ShaderNodeLayerWeight", "ShaderNodeAmbientOcclusion", "ShaderNodeTexNoise"):
                if unsafe in src:
                    errors.append(f"materials.py: {unsafe} detected (risk of silent glTF Base Color/Alpha strip)")

    for w in warnings:
        print(f"[WARN] {w}")
    for e in errors:
        print(f"[FAIL] {e}")

    print(f"[VERIFY] Checked {len(py_files)} Python files -> {len(errors)} errors, {len(warnings)} warnings")
    return len(errors) == 0


if __name__ == "__main__":
    sys.exit(0 if verify_all() else 1)
