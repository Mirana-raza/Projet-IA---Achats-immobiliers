# ImmoBudget Île-de-France — EAR212

Projet individuel du Master SEND, CNAM — cours « Coder avec l'IA » (V0.5.3).

La version remise lors du rendu est conservée sur la branche `main`, avec l'étiquette `rendu-v0.5.2`. La V0.5.3 reprend les pistes d'amélioration proposées par l'enseignant après correction.

**Vérification rapide** (moins d'une minute, sans Internet), depuis le dossier qui contient `main.py` :

```powershell
python -m pip install -r requirements.txt
python -m pytest
python main.py --demo --check
```

Résultats attendus : `70 passed`, puis un résumé terminé par `VÉRIFICATION RÉUSSIE`. Chaque commande se termine d'elle-même. Les mêmes commandes sont exécutées automatiquement par GitHub Actions (onglet **Actions** du dépôt) sous Windows, macOS et Linux, avec Python 3.11 à 3.13, ainsi que `python main.py --check` sur les vraies données téléchargées depuis zéro.

## Objectif

**Où acheter avec mon budget en Île-de-France ?**

L'utilisateur indique un budget, une surface et un type de bien (appartement ou maison). ImmoBudget s'appuie sur les ventes immobilières réelles de 2024 (DVF) pour lui montrer, sur une carte, les communes et arrondissements parisiens où ce projet est compatible avec les prix médians observés.

L'application propose :

- une réponse immédiate (« 374 zones sur 495 sont dans votre budget ») et une carte : dans le budget, hors budget, ou non classée faute de ventes suffisantes. On zoome avec les boutons + et −, on se déplace en faisant glisser la carte, et la molette fait défiler la page ;
- des repères sur la carte : contours et noms des 8 départements ;
- pour chaque commune, une indication concrète au survol : « environ 62 m² ici » ou « il manque environ 35 000 € » ;
- un seuil minimal de ventes par zone, réglable dans les options avancées ;
- les 10 zones les plus chères ;
- un tableau de toutes les zones, triable par colonne et filtrable par nom de commune ; il affiche 15 lignes et défile après un clic, sans gêner le défilement de la page ;
- un comparatif 2023–2024 : indicateurs, graphique, carte et tableau triable des évolutions.

L'estimation repose sur des ventes passées : ce n'est ni une annonce, ni une garantie de prix, ni un indice officiel.

## Installation

```powershell
python -m pip install -r requirements.txt
```

Compatible Python 3.11 à 3.13 (développé avec 3.13). Sous Windows, remplacer `python` par `py` si la commande n'est pas reconnue. Aucune clé d'API n'est nécessaire.

## Lancement

```powershell
python main.py
```

L'application s'ouvre sur http://127.0.0.1:8501/. C'est un serveur web local : **il reste actif tant qu'on ne l'arrête pas**, c'est normal. Arrêter avec Ctrl+C ; `--port 8502` si le port est occupé.

Au premier lancement, une connexion Internet est nécessaire : le programme télécharge les 16 fichiers DVF (8 départements × 2 ans) et les contours des communes dans `data/`, puis les réutilise. Si les données 2023 sont indisponibles, un avertissement s'affiche et le simulateur 2024 reste utilisable.

Pour un aperçu immédiat, sans téléchargement : `python main.py --demo` (données **fictives**, signalées comme telles à l'écran).

Pour vérifier sans lancer de serveur : `python main.py --check` (données réelles) ou `python main.py --demo --check`. Le programme charge les données, construit la page, affiche un résumé (ventes retenues, zones dans le budget, évolution 2023–2024) et se termine.

## Architecture

| Fichier | Rôle |
|---|---|
| `main.py` | Serveur HTTP local, validation des paramètres, préparation des pages et graphiques Plotly |
| `static/` | Style (`style.css`), interactions (`script.js`) et gabarits HTML (`template.html`, `evolution_template.html`), insérés dans la page générée |
| `data_loader.py` | Téléchargement et mise en cache des sources (chemins relatifs au code) |
| `analysis.py` | Nettoyage des ventes, statistiques par zone, simulateur, harmonisation géographique, évolution 2023–2024 |
| `geography.py` | Contours et noms des départements (fusion des contours des communes) ; contours allégés pour l'affichage |
| `demo.py` | Données fictives du mode démonstration |
| `tests/` | Tests automatisés (pytest) |
| `.github/workflows/` | Vérification automatique sur GitHub à chaque envoi |
| `audit/` | Scripts de contrôle sur données réelles et leurs rapports (`audit/rapports/`) |
| `CODE_REVIEW.md` | Relecture indépendante du code par un second modèle |

Sources : [DVF géolocalisées](https://www.data.gouv.fr/datasets/demandes-de-valeurs-foncieres-geolocalisees/) (DGFiP / Etalab) et [API Découpage administratif](https://geo.api.gouv.fr/decoupage-administratif/communes).

## Tests

```powershell
python -m pytest
python -m pytest --cov=analysis --cov=data_loader --cov=demo --cov=geography --cov=main --cov-report=term-missing
```

**70 tests réussis, 95 % de couverture** (analysis 100 %, demo 100 %, main 96 %, data_loader 93 %, geography 90 %). `python main.py --check` a aussi été exécuté sur les données DVF réelles : 109 032 ventes 2024, 374 zones sur 495 pour le scénario de référence, 919 zones comparables et −4,9 %. Également vérifiés avec les versions les plus anciennes autorisées par `requirements.txt` (pandas 2.0, numpy 1.24, plotly 5.18, shapely 2.0) sous Python 3.11. Les tests utilisent des données synthétiques et des téléchargements simulés. Les chiffres sur données réelles proviennent des scripts de `audit/` (par exemple `python audit/verifier_v05.py`).

## Choix et limites

**Une vente = une mutation.** Dans DVF, une vente (`id_mutation`) peut s'étendre sur plusieurs lignes et plusieurs logements, avec un seul prix global. Pour ne pas fausser le prix au m², seules les mutations contenant **exactement un** appartement ou une maison sont retenues (les dépendances sont acceptées). En 2024, cela donne 109 032 ventes retenues sur 160 860 mutations ; 39 467 des mutations écartées ne contenaient aucun logement. Ce filtre prudent peut introduire un biais de sélection.

**Logements répétés.** DVF répète un même logement une fois par nature de terrain de la parcelle (sol, jardin, terrain d'agrément). Sur 7 588 mutations 2024 à plusieurs lignes de logement, 3 997 décrivaient en réalité le même logement (même type, surface et nombre de pièces), dont 3 989 sur la même parcelle ; ce sont surtout des maisons de grande couronne (3 619, contre 378 appartements). Ces lignes sont désormais fusionnées quand type, surface, pièces et parcelle sont identiques : +3 989 ventes en 2024, +4 425 en 2023, et 113 zones de plus classées pour les maisons.

**Médiane plutôt que moyenne.** Le prix d'une zone est la médiane des prix au m² individuels. Les valeurs extrêmes sont conservées : une analyse de sensibilité (exclusion des 1 % extrêmes) change très peu les résultats pour les appartements, mais davantage pour le scénario « maison à petit budget », où les zones accessibles sont rares.

**Seuil de ventes.** Une zone n'est classée qu'à partir de 5 ventes (réglable). En dessous, elle apparaît en gris « non classée », ce qui ne veut pas dire « hors budget ».

**Zones fragiles dans le comparatif.** 204 des 919 zones comparables comptent moins de 10 ventes pour une des deux années. Une seule vente atypique y déplace fortement la médiane : leurs évolutions sont 2,5 fois plus dispersées que celles des autres zones (écart-type de 18,8 points contre 7,5), et elles occuperaient 15 des 20 barres du graphique des plus fortes hausses et baisses. Elles sont donc exclues de ce graphique, mais restent dans le tableau, marquées « peu de ventes ».

**Coût estimé = prix médian au m² × surface**, hors frais de notaire, travaux et financement.

**Fusion de communes.** Pierrefitte-sur-Seine a rejoint Saint-Denis le 1er janvier 2025 ([INSEE](https://www.insee.fr/fr/metadonnees/geographie/commune-deleguee/93059-pierrefitte-sur-seine)) et n'a donc plus de contour propre. Ses ventes sont regroupées sous Saint-Denis, pour les deux années, sans modifier les prix individuels.

**Comparatif 2023–2024.** Il porte sur 919 zones ayant au moins 5 ventes chaque année. La médiane des évolutions est de **−4,9 %** : 690 zones en baisse, 229 en hausse. C'est une médiane non pondérée par zone, pas un indice à qualité constante : la composition des ventes change d'une année à l'autre.

**Pistes d'amélioration.** Une recherche de commune à côté de la carte, avec zoom automatique ; une option pour inclure les frais d'achat ; un fond de carte avec les rues, qui dépendrait d'un service de tuiles externe.

**Reproductibilité.** Les liens DVF pointent vers `latest` : si les sources sont révisées, les chiffres peuvent légèrement varier. Le projet utilise des statistiques descriptives, pas de Machine Learning.

## Utilisation de l'IA

| Outil | Usage |
|---|---|
| ChatGPT | Cadrage du sujet, prototype, accompagnement à chaque version |
| DeepSeek V4 Flash (VS Code, OpenRouter) | Écriture du code, des tests et des corrections |
| GPT-6 Luna (VS Code, OpenRouter) | Relecture indépendante du code (`CODE_REVIEW.md`) |
| Claude | Relecture finale du rendu, corrections de la carte et du graphique des évolutions, refonte de l'interface et repères géographiques ; en V0.5.3, vérification des modifications sur les données réelles |

Démarche suivie à chaque étape : l'IA écrit le code, puis les tests et la couverture ; un autre modèle relit le code ; les problèmes sont corrigés avec un test pour chacun ; les résultats sont jugés sur les chiffres et les graphiques.

**Ce qu'il a fallu corriger :**

- **Géographie** : un contrôle a montré que les ventes de Pierrefitte n'avaient plus de contour → harmonisation avec Saint-Denis.
- **Étiquettes du graphique** : des étiquettes positives apparaissaient sur des barres négatives → une seule série Plotly, avec un test qui vérifie chaque association valeur/étiquette/couleur.
- **Tri du graphique** : les 10 baisses s'affichaient au-dessus des 10 hausses → tri global, avec un test sur 25 zones.
- **Légende de la carte** : la légende annonçait un gris « données insuffisantes » qui n'était jamais tracé → couche grise ajoutée, avec un test.
- **Zones fragiles** : l'analyse du rapport `RAPPORT_V052.txt` a montré que 16 des 20 barres du graphique des évolutions venaient de zones de moins de 10 ventes → graphique limité aux zones solides, avec un test.
- **Poids de la page** : sur les données réelles, la page pesait 31 Mo et mettait 8 s à s'afficher, car les contours des communes y étaient copiés 4 fois → une seule couche par carte et des contours simplifiés à 5 m près : 12 Mo et 2 à 3 s.
- **Survol de Paris** : la bulle affichait « Paris, non classée » au lieu de l'arrondissement, à cause du contour global de Paris qui recouvre les arrondissements → contour global retiré quand les arrondissements sont présents, avec un test.
- **Compatibilité** : un test avec les versions les plus anciennes autorisées a montré que Plotly 5.18 ne connaît pas le halo blanc des noms de départements → halo facultatif, avec un test.
- **Boutons de zoom (V0.5.3)** : une fois le zoom à la molette désactivé, les boutons + et −, ainsi que le retour à la vue d'ensemble, se sont révélés inopérants, car le recadrage automatique (`fitbounds`) annulait chaque zoom → cadrage fixe calculé sur l'emprise des contours, avec un test.
- **Défilement des tableaux (V0.5.3)** : une première version interceptait la molette en JavaScript et rendait le défilement saccadé ; une autre n'affichait que 15 lignes avec un bouton, mais le compteur était trompeur et la page débordait sur mobile → tableau bloqué par défaut et défilement natif après un clic, avec un test.
- **Séparation des fichiers (V0.5.3)** : la comparaison de la page avant et après a révélé des apostrophes typographiques remplacées par des apostrophes droites → corrigées ; la page générée est identique au caractère près, sur les données de démonstration comme sur les données réelles.
- **Démarrage sans 2023** : `len(sales_2023)` plantait si le chargement 2023 échouait ; le test existant tournait en mode démo et ne passait pas par ce cas → correction et test en mode réel simulé.
- **Audit erroné** : un audit automatique affirmait que `pandas` et `pytest` manquaient et citait un fichier inexistant ; la vérification manuelle l'a contredit, et ces modifications n'ont pas été appliquées.

**Ce qui a bien marché** : la génération des tests, et la relecture par un second modèle, qui a repéré des cas limites (codes commune vides, README non à jour). En V0.5.3, les trois pistes de l'enseignant ont été traitées avec l'agent de VS Code (DeepSeek V4 Flash) : demander d'abord la **mesure** avant toute modification a permis de comprendre l'origine des logements répétés avant de toucher au calcul.

| Version | Évolution |
|---|---|
| V0.1–V0.2 | Prototype, données DVF 2024, simulateur, carte, Top 10 |
| V0.3 | Audit de qualité des données, harmonisation Pierrefitte/Saint-Denis |
| V0.4 | Relecture indépendante, rejet des codes commune vides |
| V0.5–V0.5.1 | Données 2023 et comparatif d'évolution, harmonisation des deux années |
| V0.5.2 | Corrections d'affichage (étiquettes, tri, légende), démarrage sans 2023, zones fragiles exclues du graphique, nouvelle interface (réponse en une phrase, carte zoomable avec départements, menu fixe, tableaux triables et filtrables, surface possible par commune, formats français) |
| V0.5.3 | Pistes de l'enseignant : logements répétés comptés une fois (+3 989 ventes 2024), CSS/JavaScript/HTML dans `static/`, molette qui fait défiler la page ; boutons de zoom réparés, tableaux défilant après un clic, graphiques en barres sans barre d'outils |

## Captures d'écran

Captures du mode réel (données DVF 2023 et 2024), scénario : appartement de 60 m², budget de 250 000 €.

![Formulaire et indicateurs](captures/accueil.png)

![Carte d'accessibilité](captures/carte.png)

![Résultats détaillés](captures/tableau.png)

![Évolution 2023–2024](captures/evolution.png)
