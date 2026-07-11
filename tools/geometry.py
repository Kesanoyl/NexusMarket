# -*- coding: utf-8 -*-
"""Constructeurs de géométrie pour les emballages.

Trois primitives couvrent tout le rayon :
  - box()    : carton (céréales, lessive)
  - lathe()  : révolution autour de Y (bouteille, canette, bocal)
  - pouch()  : coussin gonflé (sachet de chips)

Conventions glTF : face avant en sens anti-horaire, UV origine en haut à gauche.
"""
import math


class Mesh:
    def __init__(self):
        self.positions = []
        self.normals = []
        self.uvs = []
        self.indices = []

    def quad(self, tl, bl, br, tr, normal, uv):
        """uv = (u0, v0, u1, v1) normalisé, coin haut-gauche → bas-droit."""
        u0, v0, u1, v1 = uv
        base = len(self.positions)
        self.positions += [tl, bl, br, tr]
        self.normals += [normal] * 4
        self.uvs += [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]
        self.indices += [base, base + 1, base + 2, base, base + 2, base + 3]

    def as_dict(self):
        return {"positions": self.positions, "normals": self.normals,
                "uvs": self.uvs, "indices": self.indices}


def _norm(v):
    l = math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2) or 1.0
    return (v[0] / l, v[1] / l, v[2] / l)


def box(w, h, d, rects):
    """rects: dict face -> (u0,v0,u1,v1). Faces: front, back, left, right, top, bottom."""
    m = Mesh()
    x, y, z = w / 2, h / 2, d / 2
    m.quad((-x, y, z), (-x, -y, z), (x, -y, z), (x, y, z), (0, 0, 1), rects["front"])
    m.quad((x, y, -z), (x, -y, -z), (-x, -y, -z), (-x, y, -z), (0, 0, -1), rects["back"])
    m.quad((-x, y, -z), (-x, -y, -z), (-x, -y, z), (-x, y, z), (-1, 0, 0), rects["left"])
    m.quad((x, y, z), (x, -y, z), (x, -y, -z), (x, y, -z), (1, 0, 0), rects["right"])
    m.quad((-x, y, -z), (-x, y, z), (x, y, z), (x, y, -z), (0, 1, 0), rects["top"])
    m.quad((-x, -y, z), (-x, -y, -z), (x, -y, -z), (x, -y, z), (0, -1, 0), rects["bottom"])
    return m.as_dict()


def lathe(profile, rect, segments=96, smooth=True):
    """profile: liste de (rayon, y) du bas vers le haut. rect = zone d'atlas enroulée.

    UV : u tourne autour de l'axe, v suit la longueur d'arc du profil.
    Les extrémités de rayon 0 sont fermées automatiquement (pôles).
    """
    u0, v0, u1, v1 = rect
    m = Mesh()

    # Longueur d'arc cumulée -> v, pour que la texture ne s'étire pas
    arc = [0.0]
    for i in range(1, len(profile)):
        dr = profile[i][0] - profile[i - 1][0]
        dy = profile[i][1] - profile[i - 1][1]
        arc.append(arc[-1] + math.hypot(dr, dy))
    total = arc[-1] or 1.0
    vs = [v1 + (v0 - v1) * (a / total) for a in arc]  # bas du profil -> bas du rect

    # Normale du profil (2D) en chaque point, lissée entre segments adjacents
    def seg_normal(i):
        dr = profile[i + 1][0] - profile[i][0]
        dy = profile[i + 1][1] - profile[i][1]
        l = math.hypot(dr, dy) or 1.0
        return (dy / l, -dr / l)  # perpendiculaire, pointant vers l'extérieur

    pnorm = []
    for i in range(len(profile)):
        if i == 0:
            n = seg_normal(0)
        elif i == len(profile) - 1:
            n = seg_normal(len(profile) - 2)
        elif smooth:
            a, b = seg_normal(i - 1), seg_normal(i)
            n = (a[0] + b[0], a[1] + b[1])
            l = math.hypot(*n) or 1.0
            n = (n[0] / l, n[1] / l)
        else:
            n = seg_normal(i)
        pnorm.append(n)

    grid = []
    for i, (r, y) in enumerate(profile):
        row = []
        for s in range(segments + 1):
            t = s / segments
            # Décalage d'un quart de tour : le centre de l'atlas (u=0.5) fait face
            # à la caméra (+Z), et la couture se retrouve cachée derrière (-Z).
            ang = math.pi / 2 + (t - 0.5) * 2 * math.pi
            ca, sa = math.cos(ang), math.sin(ang)
            pos = (r * ca, y, r * sa)
            nr, ny = pnorm[i]
            nrm = _norm((nr * ca, ny, nr * sa)) if (r > 1e-6 or abs(nr) > 1e-6) else (0, 1 if ny > 0 else -1, 0)
            uvp = (u0 + (u1 - u0) * t, vs[i])
            row.append((pos, nrm, uvp))
        grid.append(row)

    for i in range(len(profile) - 1):
        for s in range(segments):
            a, b = grid[i][s], grid[i][s + 1]
            c, dd = grid[i + 1][s + 1], grid[i + 1][s]
            r_lo = profile[i][0]
            r_hi = profile[i + 1][0]
            base = len(m.positions)
            for p, n, t in (a, b, c, dd):
                m.positions.append(p)
                m.normals.append(n)
                m.uvs.append(t)
            # Triangles dégénérés évités sur les pôles (rayon nul)
            if r_lo > 1e-6:
                m.indices += [base, base + 1, base + 2]
            if r_hi > 1e-6:
                m.indices += [base, base + 2, base + 3]
    return m.as_dict()


def pouch(w, h, d, front_rect, back_rect, nx=48, ny=56, px=0.85, py=1.7):
    """Sachet : deux nappes bombées se rejoignant sur un bord soudé plat.

    z = (d/2) * sin(pi*u)^px * sin(pi*v)^py  →  bombé au centre, plat sur les soudures.
    L'exposant py élevé aplatit le haut et le bas comme la soudure d'un vrai sachet.
    """
    m = Mesh()

    def build(sign, rect, flip_u):
        u0, v0, u1, v1 = rect
        base = len(m.positions)
        for j in range(ny + 1):
            v = j / ny
            for i in range(nx + 1):
                u = i / nx
                bulge = (math.sin(math.pi * u) ** px) * (math.sin(math.pi * v) ** py)
                x = (u - 0.5) * w
                y = (0.5 - v) * h
                z = sign * (d / 2) * bulge
                m.positions.append((x, y, z))

                # Normale analytique de la nappe z = sign * g(u,v).
                # Par symétrie miroir, la nappe arrière porte la même normale avec z inversé :
                #   n = normalize(-dg/dx, -dg/dy, sign)
                su, sv = math.sin(math.pi * u), math.sin(math.pi * v)
                if su < 1e-5 or sv < 1e-5:
                    n = (0.0, 0.0, float(sign))       # bord soudé : la nappe est verticale
                else:
                    dg_du = (d / 2) * px * (su ** (px - 1)) * math.cos(math.pi * u) * math.pi * (sv ** py)
                    dg_dv = (d / 2) * py * (sv ** (py - 1)) * math.cos(math.pi * v) * math.pi * (su ** px)
                    dg_dx = dg_du / w                  # x = (u - 0.5) * w
                    dg_dy = -dg_dv / h                 # y = (0.5 - v) * h
                    n = _norm((-dg_dx, -dg_dy, float(sign)))
                m.normals.append(n)

                tu = (1 - u) if flip_u else u
                m.uvs.append((u0 + (u1 - u0) * tu, v0 + (v1 - v0) * v))

        for j in range(ny):
            for i in range(nx):
                a = base + j * (nx + 1) + i
                b = a + 1
                c = a + (nx + 1) + 1
                dd = a + (nx + 1)
                if sign > 0:   # nappe avant : sens anti-horaire vu de +Z
                    m.indices += [a, dd, c, a, c, b]
                else:          # nappe arrière : winding inversé
                    m.indices += [a, b, c, a, c, dd]

    build(+1, front_rect, flip_u=False)
    build(-1, back_rect, flip_u=True)
    return m.as_dict()
