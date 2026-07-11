# -*- coding: utf-8 -*-
"""Relit les .glb produits et vérifie qu'ils sont conformes glTF 2.0.

Contrôles : entête, chunks, offsets/longueurs des bufferViews, bornes des accessors,
indices dans les bornes, normales unitaires, UV dans [0,1].
Extrait aussi la texture pour inspection visuelle.
"""
import json
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MODELS = os.path.join(ROOT, "assets", "models")
DUMP = sys.argv[1] if len(sys.argv) > 1 else None


def check(path):
    raw = open(path, "rb").read()
    magic, version, length = struct.unpack("<III", raw[:12])
    assert magic == 0x46546C67, "magic glTF invalide"
    assert version == 2, "version != 2"
    assert length == len(raw), "longueur d'entête != taille du fichier"

    off, chunks = 12, {}
    while off < len(raw):
        clen, ctype = struct.unpack("<II", raw[off:off + 8])
        chunks[ctype] = raw[off + 8: off + 8 + clen]
        off += 8 + clen
    assert 0x4E4F534A in chunks, "chunk JSON absent"
    assert 0x004E4942 in chunks, "chunk BIN absent"

    g = json.loads(chunks[0x4E4F534A])
    bin_ = chunks[0x004E4942]
    assert g["buffers"][0]["byteLength"] <= len(bin_), "buffer plus grand que le chunk BIN"

    for i, v in enumerate(g["bufferViews"]):
        end = v["byteOffset"] + v["byteLength"]
        assert end <= len(bin_), "bufferView %d déborde du BIN" % i
        assert v["byteOffset"] % 4 == 0, "bufferView %d non aligné sur 4 octets" % i

    def read(acc_i):
        a = g["accessors"][acc_i]
        v = g["bufferViews"][a["bufferView"]]
        blob = bin_[v["byteOffset"]: v["byteOffset"] + v["byteLength"]]
        n = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[a["type"]]
        fmt = "I" if a["componentType"] == 5125 else "f"
        vals = struct.unpack("<%d%s" % (a["count"] * n, fmt), blob[:a["count"] * n * 4])
        return [vals[i:i + n] for i in range(0, len(vals), n)] if n > 1 else list(vals)

    prim = g["meshes"][0]["primitives"][0]
    idx = read(prim["indices"])
    pos = read(prim["attributes"]["POSITION"])
    nrm = read(prim["attributes"]["NORMAL"])
    uvs = read(prim["attributes"]["TEXCOORD_0"])

    assert len(pos) == len(nrm) == len(uvs), "nombre de sommets incohérent entre attributs"
    assert len(idx) % 3 == 0, "indices non multiples de 3"
    assert max(idx) < len(pos), "index hors bornes (%d >= %d)" % (max(idx), len(pos))

    # min/max de l'accessor POSITION (obligatoire en glTF, utilisé pour le frustum culling)
    a = g["accessors"][prim["attributes"]["POSITION"]]
    for axis in range(3):
        real_min = min(p[axis] for p in pos)
        real_max = max(p[axis] for p in pos)
        assert abs(a["min"][axis] - real_min) < 1e-5, "accessor min faux"
        assert abs(a["max"][axis] - real_max) < 1e-5, "accessor max faux"

    bad_n = sum(1 for n in nrm if abs(math.sqrt(n[0]**2 + n[1]**2 + n[2]**2) - 1) > 1e-3)
    bad_uv = sum(1 for u in uvs if not (-1e-4 <= u[0] <= 1.0001 and -1e-4 <= u[1] <= 1.0001))

    # Triangles dégénérés (aire nulle) : tolérés mais on les compte
    degen = 0
    for i in range(0, len(idx), 3):
        a1, b1, c1 = pos[idx[i]], pos[idx[i + 1]], pos[idx[i + 2]]
        ux, uy, uz = b1[0] - a1[0], b1[1] - a1[1], b1[2] - a1[2]
        vx, vy, vz = c1[0] - a1[0], c1[1] - a1[1], c1[2] - a1[2]
        cx, cy, cz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        if math.sqrt(cx * cx + cy * cy + cz * cz) < 1e-9:
            degen += 1

    img_view = g["bufferViews"][g["images"][0]["bufferView"]]
    jpg = bin_[img_view["byteOffset"]: img_view["byteOffset"] + img_view["byteLength"]]
    assert jpg[:2] == b"\xff\xd8", "la texture n'est pas un JPEG valide"

    if DUMP:
        os.makedirs(DUMP, exist_ok=True)
        name = os.path.basename(path).replace(".glb", ".jpg")
        open(os.path.join(DUMP, name), "wb").write(jpg.rstrip(b"\x00"))

    mat = g["materials"][0]["pbrMetallicRoughness"]
    return dict(tris=len(idx) // 3, verts=len(pos), bad_n=bad_n, bad_uv=bad_uv,
                degen=degen, metal=mat["metallicFactor"], rough=mat["roughnessFactor"])


ok = True
print("Vérification des .glb\n" + "-" * 72)
for f in sorted(os.listdir(MODELS)):
    if not f.endswith(".glb"):
        continue
    try:
        r = check(os.path.join(MODELS, f))
        flag = "OK "
        if r["bad_n"] or r["bad_uv"]:
            flag, ok = "!! ", False
        print("%s%-20s %5d tri  normales KO:%d  UV hors bornes:%d  degen:%d  metal %.2f rough %.2f"
              % (flag, f, r["tris"], r["bad_n"], r["bad_uv"], r["degen"], r["metal"], r["rough"]))
    except AssertionError as e:
        ok = False
        print("ECHEC %-20s %s" % (f, e))
print("-" * 72)
print("RESULTAT :", "tous les modeles sont valides" if ok else "des modeles sont invalides")
sys.exit(0 if ok else 1)
