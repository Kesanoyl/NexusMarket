# -*- coding: utf-8 -*-
"""Catalogue NexusB Market : chaque service de l'agence = un produit de supermarché.

Source de vérité partagée : build_models.py bake ces données dans les textures,
et export_catalog.py les réexporte en JSON pour le site (prix, EAN, nutrition).
"""

# Palette « rayon supermarché » (cohérente avec la DA ticket de caisse)
PAPER = (244, 241, 232)   # papier thermique
INK = (17, 17, 17)        # encre
RED = (228, 0, 43)        # rouge promo
YELLOW = (255, 212, 0)    # jaune étiquette
GREEN = (0, 132, 61)      # vert « bio »
BLUE = (0, 82, 204)
VIOLET = (91, 44, 160)
ORANGE = (240, 90, 20)

PRODUCTS = [
    {
        "id": "click-collect",
        "title": "CLICK & COLLECT",
        "shape": "box",
        "dims": (1.00, 1.50, 0.36),
        "brand": "NEXUSB",
        "name": "CLICK &\nCOLLECT",
        "range": "Vente en ligne",
        "claim": "PANIER + PAIEMENT SÉCURISÉ",
        "net": "900 g",
        "unit": "le site",
        "price": 1490.00,
        "ean": "340100000001",          # 12 chiffres, la clé est calculée
        "aisle": "RAYON 01 — ÉPICERIE",
        "bg": RED,
        "ink": (255, 255, 255),
        "accent": YELLOW,
        "metallic": 0.0,
        "rough": 0.72,
        "desc": "Ton commerce prend les commandes et encaisse directement sur ton site : panier, paiement sécurisé Stripe et suivi de commande. Parfait pour le click & collect.",
        "nutrition": [
            ("Commandes en ligne", "illimitées"),
            ("Paiement sécurisé", "Stripe"),
            ("Back-office cuisine", "inclus"),
            ("Comptes clients", "inclus"),
            ("dont commissions cachées", "0 %"),
        ],
        "ingredients": "Panier, tunnel de commande, paiement Stripe, comptes clients, back-office, notifications e-mail. Sans commission sur les ventes.",
    },
    {
        "id": "reservation-app",
        "title": "RESERVA BOOST",
        "shape": "can",
        "dims": (0.34, 1.15, 0.34),
        "brand": "NEXUSB",
        "name": "RESERVA\nBOOST",
        "range": "Réservation & app mobile",
        "claim": "RÉSERVE EN 3 CLICS",
        "net": "33 cl",
        "unit": "l'app",
        "price": 1890.00,
        "ean": "340100000002",
        "aisle": "RAYON 02 — BOISSONS",
        "bg": BLUE,
        "ink": (255, 255, 255),
        "accent": YELLOW,
        "metallic": 0.85,
        "rough": 0.30,
        "desc": "Tes clients réservent ou commandent en quelques clics, depuis le web ou une vraie application mobile installée à ton nom sur leur téléphone.",
        "nutrition": [
            ("Réservation en ligne", "24 h/24"),
            ("Application mobile", "iOS + Android"),
            ("Rappels automatiques", "SMS / e-mail"),
            ("Programme fidélité", "inclus"),
            ("dont double réservation", "0 %"),
        ],
        "ingredients": "Moteur de réservation, calendrier de disponibilités, application mobile à ton nom, rappels automatiques, fidélité.",
    },
    {
        "id": "design",
        "title": "DESIGN EXTRA VIERGE",
        "shape": "bottle",
        "dims": (0.30, 1.45, 0.30),
        "brand": "NEXUSB",
        "name": "DESIGN\nEXTRA VIERGE",
        "range": "Design qui marque",
        "claim": "PREMIÈRE PRESSION À FROID",
        "net": "75 cl",
        "unit": "l'identité",
        "price": 990.00,
        "ean": "340100000003",
        "aisle": "RAYON 03 — ÉPICERIE FINE",
        "bg": GREEN,
        "ink": (255, 255, 255),
        "accent": YELLOW,
        "metallic": 0.10,
        "rough": 0.18,
        "desc": "Une identité unique, des animations et des effets modernes qui donnent tout de suite confiance à tes visiteurs. Zéro template.",
        "nutrition": [
            ("Direction artistique", "sur-mesure"),
            ("Maquettes avant code", "incluses"),
            ("Animations & effets", "inclus"),
            ("Responsive mobile", "100 %"),
            ("dont template acheté", "0 g"),
        ],
        "ingredients": "Direction artistique, maquettes validées avant développement, système de couleurs et typographie, animations, déclinaison mobile.",
    },
    {
        "id": "seo-perf",
        "title": "SEO CHIPS",
        "shape": "pouch",
        "dims": (0.95, 1.20, 0.34),
        "brand": "NEXUSB",
        "name": "SEO\nCHIPS",
        "range": "Rapide & visible sur Google",
        "claim": "ULTRA CROUSTILLANT",
        "net": "150 g",
        "unit": "la visibilité",
        "price": 690.00,
        "ean": "340100000004",
        "aisle": "RAYON 04 — APÉRITIF",
        "bg": ORANGE,
        "ink": (17, 17, 17),
        "accent": INK,
        "metallic": 0.55,
        "rough": 0.28,
        "desc": "Un site qui s'affiche instantanément et qui remonte dans les recherches Google — pour que plus de clients te trouvent tout seuls.",
        "nutrition": [
            ("Score PageSpeed", "95+/100"),
            ("Référencement Google", "optimisé"),
            ("Fiche Google Maps", "incluse"),
            ("Temps de chargement", "< 1 s"),
            ("dont temps d'attente", "0 s"),
        ],
        "ingredients": "Optimisation technique, balises et données structurées, fiche Google Business, images compressées, suivi des positions.",
    },
    {
        "id": "automatisation",
        "title": "AUTOMATISATION",
        "shape": "jar",
        "dims": (0.62, 0.86, 0.62),
        "brand": "NEXUSB",
        "name": "AUTO\nMATION",
        "range": "On automatise pour toi",
        "claim": "CONSERVE 12 MOIS",
        "net": "420 g",
        "unit": "le temps gagné",
        "price": 790.00,
        "ean": "340100000005",
        "aisle": "RAYON 05 — CONSERVES",
        "bg": VIOLET,
        "ink": (255, 255, 255),
        "accent": YELLOW,
        "metallic": 0.05,
        "rough": 0.22,
        "desc": "Emails de confirmation, relances, contenus… on met en place les automatismes qui te font gagner du temps chaque jour, sans y penser.",
        "nutrition": [
            ("E-mails automatiques", "illimités"),
            ("Relances clients", "programmées"),
            ("Heures gagnées / mois", "~ 20 h"),
            ("Mise en route", "on s'en occupe"),
            ("dont tâches manuelles", "0"),
        ],
        "ingredients": "Confirmations automatiques, relances panier, rapports hebdomadaires, connexion à tes outils existants.",
    },
    {
        "id": "cle-en-main",
        "title": "PACK TOUT-EN-UN",
        "shape": "box",
        "dims": (1.22, 1.66, 0.44),
        "brand": "NEXUSB",
        "name": "PACK\nTOUT-EN-UN",
        "range": "Clé en main & suivi",
        "claim": "FORMAT FAMILIAL — LE + AVANTAGEUX",
        "net": "2 kg",
        "unit": "tout compris",
        "price": 2990.00,
        "ean": "340100000006",
        "aisle": "RAYON 06 — LOT ÉCONOMIQUE",
        "bg": INK,
        "ink": (255, 255, 255),
        "accent": YELLOW,
        "metallic": 0.0,
        "rough": 0.65,
        "desc": "Mise en ligne, nom de domaine, hébergement et accompagnement. Ton site évolue, on s'occupe de toute la technique. Tous les rayons dans un seul carton.",
        "nutrition": [
            ("Tous les produits", "inclus"),
            ("Nom de domaine", "1 an offert"),
            ("Hébergement", "1 an offert"),
            ("Support & évolutions", "12 mois"),
            ("dont surprise sur la facture", "0 €"),
        ],
        "ingredients": "Le catalogue complet : vente en ligne, réservation, design, SEO, automatisation. Domaine, hébergement et support inclus 12 mois.",
    },
]


def ean13_check_digit(twelve: str) -> str:
    """Calcule la 13e clé de contrôle EAN-13."""
    assert len(twelve) == 12 and twelve.isdigit(), twelve
    total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(twelve))
    return str((10 - total % 10) % 10)


def full_ean(p) -> str:
    return p["ean"] + ean13_check_digit(p["ean"])


def price_fr(value: float) -> str:
    """1490.0 -> '1 490,00'"""
    s = f"{value:,.2f}".replace(",", " ").replace(".", ",")
    return s
