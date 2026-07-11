# NexusB Market

Site vitrine de l'agence **NexusB**, conçu comme un **supermarché** : chaque prestation est
un emballage posé en rayon, modélisé en 3D et rendu en temps réel dans le navigateur
(Three.js / WebGL). Le visiteur remplit son panier et repart avec un **ticket de caisse**
qui vaut devis.

## Ce qu'il y a dedans

- **`index.html`** — tout le site (HTML + CSS + JS, aucune étape de build).
  Three.js et GSAP sont chargés depuis un CDN.
- **`assets/models/*.glb`** — les 6 emballages en 3D (glTF 2.0 binaire).
- **`assets/catalog.json`** — le catalogue : prix, code EAN, tableau nutritionnel, textes.
- **`tools/`** — le générateur qui fabrique les emballages.

## Modifier un prix, un texte, un produit

Tout part de **`tools/catalog.py`** : le prix, le nom, le tableau nutritionnel, la couleur.
On modifie, puis on régénère :

```bash
python -m pip install Pillow      # une seule fois
python tools/build_models.py      # refabrique les .glb ET assets/catalog.json
python tools/verify_glb.py        # contrôle que les modèles sont valides
```

Le site relit `catalog.json` tout seul, donc **le prix affiché à l'écran et le prix imprimé
sur l'emballage 3D ne peuvent pas diverger** : ils viennent du même fichier.

## Comment les emballages sont fabriqués

Sans Blender — les `.glb` sont générés par programme :

| Fichier | Rôle |
|---|---|
| `catalog.py` | Les 6 produits : forme, dimensions, couleurs, prix, EAN, textes. |
| `geometry.py` | 3 primitives : `box` (carton), `lathe` (bouteille / canette / bocal), `pouch` (sachet bombé). |
| `build_models.py` | Dessine la texture d'emballage (Pillow) et assemble le `.glb`. |
| `gltf.py` | Écrit le glTF 2.0 binaire à la main, sans dépendance. |
| `verify_glb.py` | Relit les `.glb` : entête, offsets, normales unitaires, UV, triangles dégénérés. |

Les **codes-barres sont de vrais EAN-13** avec clé de contrôle calculée : ils sont scannables,
sur l'emballage 3D comme sur le ticket de caisse.

## Déploiement

Site statique sur Render (`render.yaml`, `staticPublishPath: .`).
Chaque `git push origin main` redéploie automatiquement.

## Ce qui reste à faire

**Photos argentiques des emballages physiques.** Le concept d'origine prévoyait d'imprimer
puis de photographier les packagings, pour opposer le tirage analogique au rendu numérique.
Les textures sont déjà imprimables en haute définition (les atlas sortis par
`tools/build_models.py`) : il ne manque que le tirage et la prise de vue.
