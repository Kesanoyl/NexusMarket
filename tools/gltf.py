# -*- coding: utf-8 -*-
"""Écriture de fichiers .glb (glTF 2.0 binaire) sans dépendance externe.

Un GLB = header 12 o + chunk JSON + chunk BIN.
On empaquette dans le BIN : indices, positions, normales, UV, puis l'image JPEG.
"""
import json
import struct

GL_UNSIGNED_INT = 5125
GL_FLOAT = 5126
GL_ARRAY_BUFFER = 34962
GL_ELEMENT_ARRAY_BUFFER = 34963


def _pad4(b: bytes, fill: bytes = b"\x00") -> bytes:
    r = len(b) % 4
    return b if r == 0 else b + fill * (4 - r)


def write_glb(path, mesh, image_bytes, material, name="product"):
    """mesh: dict(positions=[(x,y,z)...], normals=[...], uvs=[(u,v)...], indices=[i,...])
    material: dict(metallic=float, rough=float)
    """
    pos, nrm, uv, idx = mesh["positions"], mesh["normals"], mesh["uvs"], mesh["indices"]

    idx_blob = struct.pack(f"<{len(idx)}I", *idx)
    pos_blob = struct.pack(f"<{len(pos) * 3}f", *[c for v in pos for c in v])
    nrm_blob = struct.pack(f"<{len(nrm) * 3}f", *[c for v in nrm for c in v])
    uv_blob = struct.pack(f"<{len(uv) * 2}f", *[c for v in uv for c in v])

    buffers, views, offset = [], [], 0

    def add_view(blob, target=None):
        nonlocal offset
        blob = _pad4(blob)
        view = {"buffer": 0, "byteOffset": offset, "byteLength": len(blob)}
        if target:
            view["target"] = target
        views.append(view)
        buffers.append(blob)
        offset += len(blob)
        return len(views) - 1

    v_idx = add_view(idx_blob, GL_ELEMENT_ARRAY_BUFFER)
    v_pos = add_view(pos_blob, GL_ARRAY_BUFFER)
    v_nrm = add_view(nrm_blob, GL_ARRAY_BUFFER)
    v_uv = add_view(uv_blob, GL_ARRAY_BUFFER)
    v_img = add_view(image_bytes)

    xs = [v[0] for v in pos]
    ys = [v[1] for v in pos]
    zs = [v[2] for v in pos]

    gltf = {
        "asset": {"version": "2.0", "generator": "NexusB Market packaging generator"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": name}],
        "meshes": [{
            "name": name,
            "primitives": [{
                "attributes": {"POSITION": 1, "NORMAL": 2, "TEXCOORD_0": 3},
                "indices": 0,
                "material": 0,
            }],
        }],
        "accessors": [
            {"bufferView": v_idx, "componentType": GL_UNSIGNED_INT, "count": len(idx),
             "type": "SCALAR", "min": [min(idx)], "max": [max(idx)]},
            {"bufferView": v_pos, "componentType": GL_FLOAT, "count": len(pos),
             "type": "VEC3", "min": [min(xs), min(ys), min(zs)], "max": [max(xs), max(ys), max(zs)]},
            {"bufferView": v_nrm, "componentType": GL_FLOAT, "count": len(nrm), "type": "VEC3"},
            {"bufferView": v_uv, "componentType": GL_FLOAT, "count": len(uv), "type": "VEC2"},
        ],
        "materials": [{
            "name": f"{name}-packaging",
            "pbrMetallicRoughness": {
                "baseColorTexture": {"index": 0},
                "metallicFactor": material.get("metallic", 0.0),
                "roughnessFactor": material.get("rough", 0.6),
            },
            "doubleSided": False,
        }],
        "textures": [{"sampler": 0, "source": 0}],
        "images": [{"bufferView": v_img, "mimeType": "image/jpeg", "name": f"{name}-atlas"}],
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}],
        "bufferViews": views,
        "buffers": [{"byteLength": offset}],
    }

    json_chunk = _pad4(json.dumps(gltf, separators=(",", ":")).encode("utf-8"), b" ")
    bin_chunk = b"".join(buffers)

    total = 12 + 8 + len(json_chunk) + 8 + len(bin_chunk)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))          # magic 'glTF', version, length
        f.write(struct.pack("<II", len(json_chunk), 0x4E4F534A))    # 'JSON'
        f.write(json_chunk)
        f.write(struct.pack("<II", len(bin_chunk), 0x004E4942))     # 'BIN'
        f.write(bin_chunk)
    return total
