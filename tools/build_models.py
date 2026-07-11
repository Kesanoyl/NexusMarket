# -*- coding: utf-8 -*-
"""Fabrique les emballages : texture (Pillow) + maillage (geometry.py) -> .glb (gltf.py).

    python tools/build_models.py

Sort assets/models/<id>.glb et assets/catalog.json.
"""
import io
import json
import math
import os
import random

from PIL import Image, ImageDraw, ImageFont, ImageFilter

import catalog as C
from catalog import PRODUCTS, full_ean, price_fr
from geometry import box, lathe, pouch
from gltf import write_glb

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FONTS = os.path.join(HERE, "fonts")
OUT_MODELS = os.path.join(ROOT, "assets", "models")

BLACK = (17, 17, 17)
WHITE = (255, 255, 255)


def font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name), size)


def F_BLACK(s):  return font("ArchivoBlack-Regular.ttf", s)
def F_MONO(s):   return font("SpaceMono-Regular.ttf", s)
def F_MONOB(s):  return font("SpaceMono-Bold.ttf", s)


# ---------------------------------------------------------------- EAN-13
L_CODES = ["0001101", "0011001", "0010011", "0111101", "0100011",
           "0110001", "0101111", "0111011", "0110111", "0001011"]
G_CODES = ["0100111", "0110011", "0011011", "0100001", "0011101",
           "0111001", "0000101", "0010001", "0001001", "0010111"]
R_CODES = ["1110010", "1100110", "1101100", "1000010", "1011100",
           "1001110", "1010000", "1000100", "1001000", "1110100"]
PARITY = ["LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG",
          "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL"]


def ean13_modules(code13):
    """Retourne les 95 modules (0/1) d'un vrai code-barres EAN-13."""
    d = [int(c) for c in code13]
    bits = "101"
    for i, digit in enumerate(d[1:7]):
        bits += (L_CODES if PARITY[d[0]][i] == "L" else G_CODES)[digit]
    bits += "01010"
    for digit in d[7:]:
        bits += R_CODES[digit]
    bits += "101"
    return bits


def draw_barcode(img, xy, size, code13, fg=BLACK, bg=WHITE):
    """Code-barres EAN-13 lisible par un vrai scanner, avec quiet zone et chiffres."""
    x, y = xy
    w, h = size
    d = ImageDraw.Draw(img)
    d.rectangle([x, y, x + w, y + h], fill=bg)

    quiet = w * 0.07
    bw = (w - 2 * quiet) / 95.0
    bar_h = h * 0.72
    bits = ean13_modules(code13)
    # Les gardes (début, centre, fin) descendent plus bas que les barres de données
    guards = set(range(0, 3)) | set(range(45, 50)) | set(range(92, 95))
    for i, b in enumerate(bits):
        if b == "1":
            bx = x + quiet + i * bw
            bh = bar_h + (h * 0.10 if i in guards else 0)
            d.rectangle([bx, y + h * 0.06, bx + bw + 0.35, y + h * 0.06 + bh], fill=fg)

    # Chaque chiffre est centré sous ses propres barres (comme un vrai EAN imprimé).
    # Les dessiner en bloc les faisait se chevaucher sur les codes-barres étroits.
    f = F_MONO(max(7, int(bw * 5.2)))
    ty = y + h * 0.79

    def digit_at(module_center, ch):
        cx_ = x + quiet + module_center * bw
        d.text((cx_ - d.textlength(ch, font=f) / 2, ty), ch, font=f, fill=fg)

    digit_at(-3.5, code13[0])                      # chiffre isolé dans la quiet zone
    for i, ch in enumerate(code13[1:7]):
        digit_at(3 + i * 7 + 3.5, ch)              # groupe gauche, après la garde
    for i, ch in enumerate(code13[7:]):
        digit_at(50 + i * 7 + 3.5, ch)             # groupe droit, après la garde centrale


# ---------------------------------------------------------------- helpers dessin
def text_center(d, cx, y, txt, f, fill):
    bb = d.textbbox((0, 0), txt, font=f)
    d.text((cx - (bb[2] - bb[0]) / 2 - bb[0], y), txt, font=f, fill=fill)


def wrap(d, txt, f, max_w):
    words, lines, cur = txt.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def rotated(base, txt, f, fill, angle, box_pad=14, bg=None):
    """Rend un texte tourné (pastille promo) sur un calque transparent."""
    d0 = ImageDraw.Draw(base)
    tw = int(d0.textlength(txt, font=f))
    th = int(f.size * 1.35)
    layer = Image.new("RGBA", (tw + box_pad * 2, th + box_pad * 2), (0, 0, 0, 0))
    dl = ImageDraw.Draw(layer)
    if bg:
        dl.rectangle([0, 0, layer.width, layer.height], fill=bg)
    dl.text((box_pad, box_pad - f.size * 0.12), txt, font=f, fill=fill)
    return layer.rotate(angle, expand=True, resample=Image.BICUBIC)


def paper_grain(img, amount=7):
    """Grain d'impression : évite le rendu « plastique CG » parfaitement lisse."""
    w, h = img.size
    noise = Image.effect_noise((w, h), 18).convert("L").filter(ImageFilter.GaussianBlur(0.4))
    return Image.blend(img, Image.composite(Image.new("RGB", (w, h), WHITE), img, noise), amount / 100.0)


def price_sticker(p, side):
    """Pastille de prix jaune, façon étiquette collée de travers."""
    s = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    d = ImageDraw.Draw(s)
    d.ellipse([0, 0, side - 1, side - 1], fill=C.YELLOW, outline=BLACK, width=max(3, side // 60))
    euros, cents = price_fr(p["price"]).split(",")
    fl = F_MONOB(int(side * 0.075))
    text_center(d, side / 2, side * 0.20, "PRIX CHOC", fl, BLACK)

    # Le prix doit tenir dans la corde du cercle, sinon les gros montants débordent
    # (« 1 490,00 » sortait du disque). On réduit jusqu'à rentrer dans 74 % du diamètre.
    max_w = side * 0.74
    esize = int(side * 0.27)
    while esize > 10:
        fe = F_BLACK(esize)
        fc = F_BLACK(int(esize * 0.48))
        w_e = d.textlength(euros, font=fe)
        w_c = d.textlength(",%s €" % cents, font=fc)
        if w_e + w_c <= max_w:
            break
        esize -= 2
    x = side / 2 - (w_e + w_c) / 2
    d.text((x, side * 0.34), euros, font=fe, fill=BLACK)
    d.text((x + w_e + side * 0.008, side * 0.34 + esize * 0.42), ",%s €" % cents, font=fc, fill=BLACK)

    text_center(d, side / 2, side * 0.68, "TTC · À PARTIR DE", fl, BLACK)
    text_center(d, side / 2, side * 0.78, "SANS ABONNEMENT", fl, BLACK)
    return s.rotate(-7, expand=True, resample=Image.BICUBIC)


# ---------------------------------------------------------------- faces
def draw_front(img, rect, p):
    """Face avant : marque, nom produit, claim, poids net, pastille prix."""
    x0, y0, w, h = rect
    d = ImageDraw.Draw(img)
    ink = p["ink"]
    d.rectangle([x0, y0, x0 + w, y0 + h], fill=p["bg"])

    pad = w * 0.075
    # Bandeau de marque
    d.rectangle([x0 + pad, y0 + pad, x0 + w - pad, y0 + pad + h * 0.052], fill=ink)
    fb = F_MONOB(int(h * 0.030))
    d.text((x0 + pad + w * 0.025, y0 + pad + h * 0.010), "NEXUSB", font=fb, fill=p["bg"])
    d.text((x0 + pad + w * 0.20, y0 + pad + h * 0.010), "· MARKET ·", font=F_MONO(int(h * 0.030)), fill=p["bg"])
    fr_ = F_MONO(int(h * 0.022))
    d.text((x0 + w - pad - d.textlength(p["aisle"], font=fr_) - w * 0.02,
            y0 + pad + h * 0.016), p["aisle"], font=fr_, fill=p["bg"])

    # Nom du produit (Archivo Black, très gros)
    lines = p["name"].split("\n")
    size = int(h * 0.115)
    fn = F_BLACK(size)
    while max(d.textlength(l, font=fn) for l in lines) > w - 2 * pad and size > 20:
        size -= 4
        fn = F_BLACK(size)
    y = y0 + h * 0.15
    for l in lines:
        d.text((x0 + pad, y), l, font=fn, fill=ink)
        y += size * 1.06

    # Sous-titre = le vrai nom du service
    fs = F_MONOB(int(h * 0.030))
    d.text((x0 + pad, y + h * 0.02), p["range"].upper(), font=fs, fill=p["accent"])

    # Bandeau claim en biais
    lay = rotated(img, "  %s  " % p["claim"], F_MONOB(int(h * 0.028)), BLACK, -3, bg=p["accent"])
    img.paste(lay, (int(x0 + pad * 0.5), int(y0 + h * 0.50)), lay)

    # Pastille de prix (moitié droite)
    st = price_sticker(p, int(w * 0.46))
    img.paste(st, (int(x0 + w - pad - st.width * 0.92), int(y0 + h * 0.60)), st)

    # Tampon « certifié » : en bas à gauche, hors de la zone du titre
    # (il chevauchait le nom du produit quand il était placé en haut à droite).
    seal = Image.new("RGBA", (int(w * 0.26), int(w * 0.26)), (0, 0, 0, 0))
    ds = ImageDraw.Draw(seal)
    ds.ellipse([0, 0, seal.width - 1, seal.height - 1], outline=p["accent"], width=max(2, int(w * 0.010)))
    text_center(ds, seal.width / 2, seal.height * 0.26, "100%", F_BLACK(int(w * 0.058)), p["accent"])
    text_center(ds, seal.width / 2, seal.height * 0.54, "SUR", F_MONOB(int(w * 0.038)), p["accent"])
    text_center(ds, seal.width / 2, seal.height * 0.72, "MESURE", F_MONOB(int(w * 0.038)), p["accent"])
    seal = seal.rotate(11, expand=True, resample=Image.BICUBIC)
    img.paste(seal, (int(x0 + pad), int(y0 + h * 0.64)), seal)

    # Poids net + mentions bas de face
    fw = F_MONOB(int(h * 0.038))
    d.text((x0 + pad, y0 + h - pad - h * 0.075), "NET : %s" % p["net"], font=fw, fill=ink)
    d.text((x0 + pad, y0 + h - pad - h * 0.035),
           "CONÇU & CODÉ EN FRANCE", font=F_MONO(int(h * 0.022)), fill=ink)


def draw_back(img, rect, p):
    """Face arrière : tableau nutritionnel, ingrédients, code-barres EAN-13."""
    x0, y0, w, h = rect
    d = ImageDraw.Draw(img)
    ink = p["ink"]
    d.rectangle([x0, y0, x0 + w, y0 + h], fill=p["bg"])
    pad = w * 0.075
    inner_w = w - 2 * pad

    y = y0 + pad
    d.text((x0 + pad, y), "VALEURS TECHNIQUES", font=F_BLACK(int(h * 0.038)), fill=ink)
    y += h * 0.052
    d.text((x0 + pad, y), "pour une prestation complète",
           font=F_MONO(int(h * 0.024)), fill=ink)
    y += h * 0.042

    # Tableau nutritionnel : cadre blanc, filets, colonnes alignées
    rows = p["nutrition"]
    row_h = h * 0.048
    tbl_h = row_h * (len(rows) + 1) + h * 0.012
    d.rectangle([x0 + pad, y, x0 + pad + inner_w, y + tbl_h], fill=WHITE, outline=BLACK, width=3)
    fh = F_MONOB(int(h * 0.024))
    fr_ = F_MONO(int(h * 0.024))
    d.text((x0 + pad + w * 0.03, y + row_h * 0.28), "COMPOSITION", font=fh, fill=BLACK)
    lbl = "QUANTITÉ"
    d.text((x0 + pad + inner_w - d.textlength(lbl, font=fh) - w * 0.03,
            y + row_h * 0.28), lbl, font=fh, fill=BLACK)
    d.line([x0 + pad, y + row_h, x0 + pad + inner_w, y + row_h], fill=BLACK, width=3)
    for i, (k, v) in enumerate(rows):
        ry = y + row_h * (i + 1)
        if i:
            d.line([x0 + pad + w * 0.02, ry, x0 + pad + inner_w - w * 0.02, ry],
                   fill=(190, 190, 190), width=1)
        bold = k.startswith("dont")
        f_k = F_MONO(int(h * 0.023)) if not bold else F_MONOB(int(h * 0.023))
        d.text((x0 + pad + w * 0.03, ry + row_h * 0.28), k, font=f_k, fill=BLACK)
        f_v = F_MONOB(int(h * 0.023))
        d.text((x0 + pad + inner_w - d.textlength(v, font=f_v) - w * 0.03,
                ry + row_h * 0.28), v, font=f_v, fill=C.RED if bold else BLACK)
    y += tbl_h + h * 0.035

    # Ingrédients
    d.text((x0 + pad, y), "INGRÉDIENTS", font=F_MONOB(int(h * 0.026)), fill=ink)
    y += h * 0.036
    for line in wrap(d, p["ingredients"], F_MONO(int(h * 0.023)), inner_w):
        d.text((x0 + pad, y), line, font=F_MONO(int(h * 0.023)), fill=ink)
        y += h * 0.031
    y += h * 0.02
    for line in wrap(d, "À consommer sans modération. Se conserve indéfiniment. "
                        "Ne contient ni template, ni abonnement caché.",
                     F_MONO(int(h * 0.021)), inner_w):
        d.text((x0 + pad, y), line, font=F_MONO(int(h * 0.021)), fill=p["accent"])
        y += h * 0.028

    # Code-barres EAN-13 en bas, mentions légales à droite
    bw_, bh_ = inner_w * 0.58, h * 0.13
    bx, by = x0 + pad, y0 + h - pad - bh_
    draw_barcode(img, (bx, by), (bw_, bh_), full_ean(p))

    tx = x0 + pad + bw_ + w * 0.035
    avail = (x0 + w - pad) - tx          # le bloc de droite débordait de la face
    lines = [("NEXUSB SAS", F_MONOB(int(h * 0.023))),
             ("nexusbweb.onrender.com", None),
             ("+33 7 67 70 47 05", None),
             ("Lot n° %s" % full_ean(p)[-6:], None)]
    fx = F_MONO(int(h * 0.020))
    while max(d.textlength(t, font=f or fx) for t, f in lines) > avail and fx.size > 8:
        fx = F_MONO(fx.size - 1)
    ty = by + h * 0.005
    for t, f in lines:
        d.text((tx, ty), t, font=f or fx, fill=ink)
        ty += h * 0.026


def draw_side(img, rect, p):
    """Tranche du carton : titre lu de bas en haut, comme sur une vraie boîte en rayon.

    La zone d'atlas a déjà le ratio exact de la face (profondeur / hauteur),
    donc le texte n'est pas étiré une fois plaqué sur le modèle.
    """
    x0, y0, w, h = rect
    strip = Image.new("RGB", (int(h), int(w)), p["bg"])   # paysage, tourné ensuite
    ds = ImageDraw.Draw(strip)
    ds.rectangle([0, 0, strip.width, strip.height * 0.11], fill=p["accent"])
    ds.rectangle([0, strip.height * 0.89, strip.width, strip.height], fill=p["accent"])

    title = p["name"].replace("\n", " ")
    tail = "NET %s  ·  NEXUSB MARKET" % p["net"]
    fm = F_MONOB(int(strip.height * 0.15))
    tail_w = ds.textlength(tail, font=fm)

    # Le titre rétrécit jusqu'à laisser sa place à la mention de droite :
    # sans cette contrainte, les deux textes se chevauchaient au milieu de la tranche.
    f = F_BLACK(int(strip.height * 0.30))
    avail = strip.width * 0.90 - tail_w - strip.width * 0.04
    while ds.textlength(title, font=f) > avail and f.size > 10:
        f = F_BLACK(f.size - 2)

    ds.text((strip.width * 0.05, strip.height * 0.36), title, font=f, fill=p["ink"])
    ds.text((strip.width * 0.95 - tail_w, strip.height * 0.43), tail, font=fm, fill=p["ink"])

    img.paste(strip.rotate(90, expand=True), (int(x0), int(y0)))


def draw_cap(img, rect, p, top=True):
    """Dessus / dessous du carton."""
    x0, y0, w, h = rect
    d = ImageDraw.Draw(img)
    d.rectangle([x0, y0, x0 + w, y0 + h],
                fill=p["bg"] if top else tuple(int(c * 0.8) for c in p["bg"]))
    if top:
        text_center(d, x0 + w / 2, y0 + h * 0.16, "OUVRIR ICI", F_MONOB(int(h * 0.20)), p["ink"])
        # Chevrons dessinés à la main : Space Mono n'a pas le glyphe ▼ (il sortait en tofu)
        cy = y0 + h * 0.62
        s = h * 0.13
        for k in (-1, 0, 1):
            cx = x0 + w / 2 + k * s * 2.4
            d.polygon([(cx - s, cy - s * 0.6), (cx + s, cy - s * 0.6), (cx, cy + s * 0.8)],
                      fill=p["accent"])
    else:
        text_center(d, x0 + w / 2, y0 + h * 0.36, "NEXUSB MARKET", F_MONO(int(h * 0.18)), p["ink"])


# ---------------------------------------------------------------- atlas par forme
def atlas_box(p):
    """Atlas dimensionné d'après les proportions réelles du carton.

    Chaque zone reprend le ratio de sa face (avant = w×h, tranche = d×h, dessus = w×d),
    donc aucun texte n'est étiré une fois la texture plaquée.
    """
    w3, h3, d3 = p["dims"]
    G = 24                                   # gouttière entre zones
    FW = 720                                 # largeur de la face avant en pixels
    ppu = FW / w3                            # pixels par unité 3D
    FH = int(h3 * ppu)                       # hauteur des faces avant/arrière/tranches
    SD = int(d3 * ppu)                       # profondeur : largeur de tranche, hauteur du dessus

    r = {
        "front":  (G, G, FW, FH),
        "back":   (G * 2 + FW, G, FW, FH),
        "left":   (G * 3 + FW * 2, G, SD, FH),
        "right":  (G * 4 + FW * 2 + SD, G, SD, FH),
        "top":    (G, G * 2 + FH, FW, SD),
        "bottom": (G * 2 + FW, G * 2 + FH, FW, SD),
    }
    W = G * 5 + FW * 2 + SD * 2
    H = G * 3 + FH + SD

    img = Image.new("RGB", (W, H), p["bg"])
    draw_front(img, r["front"], p)
    draw_back(img, r["back"], p)
    draw_side(img, r["left"], p)
    draw_side(img, r["right"], p)
    draw_cap(img, r["top"], p, top=True)
    draw_cap(img, r["bottom"], p, top=False)
    uv = {k: (x / W, y / H, (x + w) / W, (y + h) / H) for k, (x, y, w, h) in r.items()}
    return img, uv


def atlas_pouch(p):
    w3, h3, _ = p["dims"]
    G = 20
    FW = 740
    FH = int(FW * h3 / w3)                   # ratio exact de la nappe du sachet
    front = (G, G, FW, FH)
    back = (G * 2 + FW, G, FW, FH)
    W, H = G * 3 + FW * 2, G * 2 + FH

    img = Image.new("RGB", (W, H), p["bg"])
    draw_front(img, front, p)
    draw_back(img, back, p)
    uv = {k: (x / W, y / H, (x + w) / W, (y + h) / H)
          for k, (x, y, w, h) in {"front": front, "back": back}.items()}
    return img, uv


def fit(d, text, maker, max_w, start):
    """Plus grande taille de police qui tient dans max_w."""
    f = maker(start)
    while d.textlength(text, font=f) > max_w and f.size > 9:
        f = maker(f.size - 2)
    return f


def atlas_wrap(p, label_top, label_bot, cap_col=None):
    """Déroulé cylindrique : bouteille / canette / bocal.

    Axe X = un tour complet. Le centre (x=0.5) fait face à la caméra, la couture
    tombe en x=0/1, donc derrière. Trois colonnes cloisonnées, chacune contrainte
    en largeur : sans ça les textes du dos débordaient sur l'étiquette avant.
    """
    W = H = 1400
    body = p["bg"]
    img = Image.new("RGB", (W, H), body)
    d = ImageDraw.Draw(img)

    cap = cap_col or tuple(int(c * 0.55) for c in body)
    d.rectangle([0, 0, W, int(H * label_top)], fill=cap)
    d.rectangle([0, int(H * label_bot), W, H], fill=cap)

    lab_y0 = int(H * (label_top + 0.05))
    lab_y1 = int(H * (label_bot - 0.05))
    lab_h = lab_y1 - lab_y0
    d.rectangle([0, lab_y0, W, lab_y1], fill=body)
    d.line([0, lab_y0, W, lab_y0], fill=p["accent"], width=7)
    d.line([0, lab_y1, W, lab_y1], fill=p["accent"], width=7)

    ink = p["ink"]

    # ---- Colonne AVANT (face caméra) ----
    fw = W * 0.42                      # largeur utile de la face avant
    cx = W * 0.5
    y = lab_y0 + lab_h * 0.08
    text_center(d, cx, y, "NEXUSB · MARKET", F_MONOB(int(lab_h * 0.048)), p["accent"])
    y += lab_h * 0.085

    lines = p["name"].split("\n")
    fn = F_BLACK(int(lab_h * 0.16))
    for l in lines:
        fn = min(fn, fit(d, l, F_BLACK, fw, fn.size), key=lambda f: f.size)
    for l in lines:
        text_center(d, cx, y, l, fn, ink)
        y += fn.size * 1.10

    y += lab_h * 0.03
    fr_ = fit(d, p["range"].upper(), F_MONOB, fw, int(lab_h * 0.045))
    text_center(d, cx, y, p["range"].upper(), fr_, p["accent"])
    y += lab_h * 0.075

    for line in wrap(d, p["claim"], F_MONO(int(lab_h * 0.040)), fw):
        text_center(d, cx, y, line, F_MONO(int(lab_h * 0.040)), ink)
        y += lab_h * 0.052

    # Pastille de prix : dans la colonne avant, sinon elle recouvrait les ingrédients
    st = price_sticker(p, int(W * 0.16))
    img.paste(st, (int(cx - st.width / 2), int(lab_y0 + lab_h * 0.52)), st)

    fnet = fit(d, "NET : %s  ·  CONÇU & CODÉ EN FRANCE" % p["net"], F_MONOB, fw, int(lab_h * 0.042))
    text_center(d, cx, lab_y1 - lab_h * 0.12,
                "NET : %s  ·  CONÇU & CODÉ EN FRANCE" % p["net"], fnet, ink)

    # ---- Colonne ARRIÈRE GAUCHE : valeurs techniques ----
    col_w = W * 0.22
    bx = W * 0.03
    ty = lab_y0 + lab_h * 0.10
    d.text((bx, ty), "VALEURS", font=F_MONOB(int(lab_h * 0.042)), fill=ink)
    ty += lab_h * 0.055
    d.text((bx, ty), "TECHNIQUES", font=F_MONOB(int(lab_h * 0.042)), fill=ink)
    ty += lab_h * 0.075
    fk = F_MONO(int(lab_h * 0.030))
    fv = F_MONOB(int(lab_h * 0.030))
    for k, v in p["nutrition"][:4]:
        for line in wrap(d, k, fk, col_w):
            d.text((bx, ty), line, font=fk, fill=ink)
            ty += lab_h * 0.040
        d.text((bx, ty), v, font=fv, fill=p["accent"])
        ty += lab_h * 0.058

    # ---- Colonne ARRIÈRE DROITE : ingrédients + code-barres ----
    rx = W * 0.75
    ty = lab_y0 + lab_h * 0.10
    d.text((rx, ty), "INGRÉDIENTS", font=F_MONOB(int(lab_h * 0.042)), fill=ink)
    ty += lab_h * 0.070
    fi = F_MONO(int(lab_h * 0.028))
    for line in wrap(d, p["ingredients"], fi, col_w):
        d.text((rx, ty), line, font=fi, fill=ink)
        ty += lab_h * 0.038

    draw_barcode(img, (rx, lab_y1 - lab_h * 0.28), (col_w, lab_h * 0.20), full_ean(p))

    return img, {"wrap": (0.0, 0.0, 1.0, 1.0)}


# ---------------------------------------------------------------- profils de révolution
def profile_bottle(w, h):
    r = w / 2
    pts = [
        (0.0, -h / 2), (r * 0.80, -h / 2), (r * 0.96, -h / 2 + h * 0.02),
        (r, -h / 2 + h * 0.06), (r, -h / 2 + h * 0.40), (r * 0.99, -h / 2 + h * 0.50),
        (r * 0.92, -h / 2 + h * 0.58), (r * 0.70, -h / 2 + h * 0.66),
        (r * 0.46, -h / 2 + h * 0.73), (r * 0.34, -h / 2 + h * 0.78),
        (r * 0.32, -h / 2 + h * 0.86), (r * 0.36, -h / 2 + h * 0.88),
        (r * 0.36, h / 2 - h * 0.01), (r * 0.30, h / 2), (0.0, h / 2),
    ]
    return pts


def profile_can(w, h):
    r = w / 2
    pts = [
        (0.0, -h / 2 + h * 0.03), (r * 0.62, -h / 2 + h * 0.015), (r * 0.86, -h / 2),
        (r * 0.97, -h / 2 + h * 0.02), (r, -h / 2 + h * 0.05), (r, h / 2 - h * 0.12),
        (r * 0.97, h / 2 - h * 0.07), (r * 0.86, h / 2 - h * 0.03),
        (r * 0.88, h / 2 - h * 0.005), (r * 0.80, h / 2), (0.0, h / 2 - h * 0.012),
    ]
    return pts


def profile_jar(w, h):
    r = w / 2
    pts = [
        (0.0, -h / 2), (r * 0.85, -h / 2), (r, -h / 2 + h * 0.05),
        (r, h / 2 - h * 0.32), (r * 0.97, h / 2 - h * 0.26),
        (r * 0.78, h / 2 - h * 0.20), (r * 0.70, h / 2 - h * 0.16),
        (r * 0.74, h / 2 - h * 0.14), (r * 0.74, h / 2 - h * 0.01),
        (r * 0.68, h / 2), (0.0, h / 2),
    ]
    return pts


# ---------------------------------------------------------------- build
def build(p):
    shape = p["shape"]
    w, h, d = p["dims"]

    if shape == "box":
        img, uv = atlas_box(p)
        mesh = box(w, h, d, uv)
    elif shape == "pouch":
        img, uv = atlas_pouch(p)
        mesh = pouch(w, h, d, uv["front"], uv["back"])
    elif shape == "bottle":
        img, uv = atlas_wrap(p, 0.05, 0.94, cap_col=(28, 28, 30))
        mesh = lathe(profile_bottle(w, h), uv["wrap"], segments=120)
    elif shape == "can":
        img, uv = atlas_wrap(p, 0.06, 0.93, cap_col=(198, 200, 205))
        mesh = lathe(profile_can(w, h), uv["wrap"], segments=120)
    elif shape == "jar":
        img, uv = atlas_wrap(p, 0.22, 0.95, cap_col=(198, 200, 205))
        mesh = lathe(profile_jar(w, h), uv["wrap"], segments=120)
    else:
        raise ValueError(shape)

    img = paper_grain(img)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=84, optimize=True, progressive=True)
    jpg = buf.getvalue()

    path = os.path.join(OUT_MODELS, "%s.glb" % p["id"])
    size = write_glb(path, mesh, jpg,
                     {"metallic": p["metallic"], "rough": p["rough"]}, name=p["id"])
    return path, size, len(mesh["positions"]), len(mesh["indices"]) // 3, len(jpg)


def export_catalog():
    """Le site lit ce JSON : mêmes prix / EAN / textes que sur les emballages."""
    data = [{
        # "name" du site = titre propre ; "name" du catalogue sert à la mise en page
        # de l'emballage (il contient un retour à la ligne).
        "id": p["id"], "shape": p["shape"], "name": p["title"],
        "range": p["range"], "claim": p["claim"], "desc": p["desc"],
        "net": p["net"], "unit": p["unit"], "price": p["price"],
        "priceFr": price_fr(p["price"]), "ean": full_ean(p), "aisle": p["aisle"],
        "color": "#%02x%02x%02x" % p["bg"],
        "accent": "#%02x%02x%02x" % p["accent"],
        "nutrition": p["nutrition"], "ingredients": p["ingredients"],
        "model": "assets/models/%s.glb" % p["id"],
    } for p in PRODUCTS]
    out = os.path.join(ROOT, "assets", "catalog.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return out


if __name__ == "__main__":
    random.seed(7)
    os.makedirs(OUT_MODELS, exist_ok=True)
    total = 0
    print("Fabrication des emballages NexusB Market\n" + "-" * 62)
    for p in PRODUCTS:
        path, size, verts, tris, jpg = build(p)
        total += size
        print("  %-15s %-7s %6.0f Ko  %5d sommets  %5d tri  (jpg %.0f Ko)  EAN %s"
              % (p["id"], p["shape"], size / 1024, verts, tris, jpg / 1024, full_ean(p)))
    print("-" * 62)
    print("  %d modèles · %.1f Mo au total" % (len(PRODUCTS), total / 1024 / 1024))
    print("  catalogue -> %s" % export_catalog())
