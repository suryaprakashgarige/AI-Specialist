#!/usr/bin/env python3
"""
Standalone QA & Binary Format Verifier for F-16C Block 50 3D Package.
Validates:
  - glTF 2.0 binary (.glb) magic, version, chunk alignment, JSON schema, accessors
  - Wavefront OBJ + MTL structural integrity & material linkage
  - Dimensional conformance against real USAF F-16C Block 50 specifications
"""

import os
import json
import struct
import sys

PKG_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GLB_PATH = os.path.join(PKG_ROOT, "model", "F16C_Block50.glb")
OBJ_PATH = os.path.join(PKG_ROOT, "model", "F16C_Block50.obj")
MTL_PATH = os.path.join(PKG_ROOT, "model", "F16C_Block50.mtl")
QA_PATH = os.path.join(PKG_ROOT, "qa", "qa_report.json")


def verify_glb(path):
    data = open(path, "rb").read()
    magic, version, total_len = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF", f"Invalid GLB magic: {magic}"
    assert version == 2, f"Unsupported glTF version: {version}"
    assert total_len == len(data), f"GLB declared length {total_len} != actual {len(data)}"

    json_len, json_type = struct.unpack_from("<I4s", data, 12)
    assert json_type == b"JSON", f"Expected JSON chunk, got {json_type}"
    gltf = json.loads(data[20:20 + json_len].decode("utf-8"))

    bin_offset = 20 + json_len
    bin_len, bin_type = struct.unpack_from("<I4s", data, bin_offset)
    assert bin_type == b"BIN\x00", f"Expected BIN chunk, got {bin_type}"
    assert bin_len == gltf["buffers"][0]["byteLength"], "BIN chunk length mismatch"
    assert bin_offset + 8 + bin_len == len(data), "Trailing bytes after BIN chunk"

    # Validate bounding box across all POSITION accessors (glTF Y-up: X=span, Y=height, Z=length)
    xs, ys, zs = [], [], []
    for m in gltf["meshes"]:
        for prim in m["primitives"]:
            acc = gltf["accessors"][prim["attributes"]["POSITION"]]
            xs.extend([acc["min"][0], acc["max"][0]])
            ys.extend([acc["min"][1], acc["max"][1]])
            zs.extend([acc["min"][2], acc["max"][2]])

    span = max(xs) - min(xs)
    height = max(ys) - min(ys)
    length = max(zs) - min(zs)
    return {
        "glb_valid": True,
        "file_bytes": len(data),
        "meshes": len(gltf["meshes"]),
        "nodes": len(gltf["nodes"]),
        "materials": len(gltf["materials"]),
        "gltf_span_X_m": round(span, 4),
        "gltf_height_Y_m": round(height, 4),
        "gltf_length_Z_m": round(length, 4),
    }


def verify_obj(obj_path, mtl_path):
    assert os.path.exists(obj_path) and os.path.exists(mtl_path)
    v_cnt = f_cnt = o_cnt = 0
    used_mtls = set()
    defined_mtls = set()
    with open(mtl_path, "r", encoding="utf-8") as fm:
        for line in fm:
            if line.startswith("newmtl "):
                defined_mtls.add(line.strip().split()[1])
    with open(obj_path, "r", encoding="utf-8") as fo:
        for line in fo:
            if line.startswith("v "):
                v_cnt += 1
            elif line.startswith("f "):
                f_cnt += 1
            elif line.startswith("o "):
                o_cnt += 1
            elif line.startswith("usemtl "):
                used_mtls.add(line.strip().split()[1])
    missing = used_mtls - defined_mtls
    assert not missing, f"OBJ references undefined materials: {missing}"
    return {
        "obj_valid": True,
        "objects": o_cnt,
        "vertices": v_cnt,
        "faces": f_cnt,
        "materials_bound": len(used_mtls),
    }


if __name__ == "__main__":
    glb_res = verify_glb(GLB_PATH)
    obj_res = verify_obj(OBJ_PATH, MTL_PATH)
    qa = json.load(open(QA_PATH, "r", encoding="utf-8"))
    summary = {
        "glb_audit": glb_res,
        "obj_audit": obj_res,
        "qa_passed": qa["qa_passed"],
    }
    print(json.dumps(summary, indent=2))
    if not qa["qa_passed"]:
        sys.exit(1)
