# Revue indépendante — ImmoBudget IDF V0.3

## Synthèse

Les 29 tests passent (`py -m pytest -q`, 1,38 s) et le rapport de couverture présent indique **98 %**. Le nettoyage et le simulateur sont simples à suivre, et les ventes complexes sont écartées par choix prudent. Les résultats de tests reposent toutefois sur des données fictives et des téléchargements simulés : ils ne valident pas à eux seuls la justesse des statistiques DVF réelles.

Je n’ai modifié aucun fichier, installé aucune bibliothèque, ni téléchargé les données DVF. Je n’ai pas consulté de secrets. Les niveaux ci-dessous distinguent les défauts observables des améliorations proposées.

## Problèmes avérés

### 1. Le README ne décrit plus la version livrée — **Mineur**

**Fichier :** `README.md`, `README.md`, `README.md`

Le README affiche encore **v0.1**, annonce **14 tests**, puis indique que la relecture indépendante n’a pas encore eu lieu. Or le code affiche V0.3, les tests présents en comptent 29 et cette revue est réalisée. Il demande aussi de refaire des contrôles réels alors qu’un rapport de contrôle V0.3 est déjà fourni.

**Correction recommandée :** mettre à jour la version, le nombre de tests et l’état d’avancement. Dire précisément quels contrôles DVF réels ont été faits, et lesquels restent à faire.

**Test à ajouter :** aucun.

### 2. Les codes de commune vides ne sont pas rejetés — **Mineur**

**Fichier :** `analysis.py`

Le nettoyage vérifie que `code_commune` n’est pas manquant, mais ne retire pas une chaîne vide ou composée d’espaces. Une telle valeur pourrait devenir un groupe statistique sans correspondance géographique.

**Correction recommandée :** rejeter les codes vides après suppression des espaces, comme le code le fait déjà pour `id_mutation`.

**Test à ajouter :** une mutation ayant `code_commune=''` ou `'  '` doit être exclue.

### 3. Les contrôles du nettoyage ne couvrent pas certains cas de mutations complexes — **Amélioration**

**Fichiers :** `analysis.py`, `test_project.py`

Le nettoyage conserve exactement une ligne résidentielle par mutation et écarte les mutations contenant certains autres types de locaux. C’est un choix conservateur documenté, pas une erreur démontrée. Les tests vérifient une duplication de ligne de logement et un cas commercial, mais ne couvrent pas les variations de prix, de commune ou de nature au sein d’une même mutation.

**Correction recommandée :** conserver la règle si elle correspond à l’objectif du projet, mais tester explicitement les incohérences entre lignes d’une mutation.

**Tests à ajouter :** mutations avec prix différents, plusieurs communes, natures différentes, ou un type de local inconnu associé à un logement.

## Améliorations recommandées, pas des bugs avérés

### Qualité des prix et valeurs extrêmes — **Amélioration**

**Fichiers :** `analysis.py`, `analysis.py`

Le prix au m² est calculé pour chaque vente retenue, puis la commune reçoit la médiane de ces prix. Cette médiane non pondérée est cohérente pour décrire une transaction « typique » et résiste mieux aux valeurs extrêmes que la moyenne. En revanche, les prix extrêmes positifs sont conservés : une valeur atypique peut donc encore influencer le résultat. La valeur foncière peut aussi inclure des éléments autres que le logement.

**Correction recommandée :** garder cette règle explicitement présentée comme un choix méthodologique. Avant toute suppression d’extrêmes, vérifier les observations et comparer les résultats avec et sans valeurs atypiques.

**Test à ajouter :** un petit jeu de transactions montrant comment la médiane réagit à une valeur extrême, sans imposer une règle arbitraire de suppression.

### Simulateur — **Amélioration**

**Fichiers :** `analysis.py`, `main.py`

Le coût estimé est le prix médian au m² multiplié par la surface ; le budget est comparé à ce coût. Cela répond à l’objectif d’un outil pédagogique, mais ne prédit pas le prix d’un bien particulier et ne prend pas en compte frais, travaux ni financement. Ces limites sont indiquées dans l’application.

**Correction recommandée :** conserver l’avertissement visible et éviter de présenter une commune « accessible » comme une garantie d’achat réel.

**Test à ajouter :** aucun indispensable au fonctionnement actuel.

### Carte et top 10 — **Amélioration**

**Fichiers :** `main.py`, `main.py`, `main.py`

Le top 10 est calculé sur les maisons et appartements réunis, indépendamment du type choisi dans le simulateur. L’interface l’indique : ce n’est donc pas un défaut caché, mais un résultat qui peut surprendre. La carte, elle, repose sur les contours fournis et n’affiche comme classées que les zones avec statistiques correspondantes.

**Correction recommandée :** garder l’explication actuelle ou préciser encore, près du titre du graphique, que le classement mélange les types de biens.

**Test à ajouter :** un test de rendu pourrait vérifier que ce libellé reste présent.

### Harmonisation géographique — **Amélioration**

**Fichier :** `analysis.py`

La règle regroupe Pierrefitte-sur-Seine avec Saint-Denis uniquement si le contour de l’ancienne commune manque et celui de Saint-Denis est présent. Les tests confirment que les ventes sont conservées et que la médiane est recalculée sur les transactions individuelles. Cette logique dépend néanmoins des codes réellement contenus dans le GeoJSON utilisé.

**Correction recommandée :** conserver le contrôle fourni par `verifier_v03.py` à chaque changement des contours, et documenter quelle version de ceux-ci a servi au résultat présenté.

**Test à ajouter :** les scénarios importants sont déjà couverts dans `test_qualite.py`.

### Reproductibilité — **Amélioration**

**Fichiers :** `requirements.txt`, `data_loader.py`

Les dépendances sont bornées par plages de versions, mais pas figées ; la géographie est récupérée depuis une API et les URL des fichiers DVF contiennent `latest`. Un autre ordinateur ou une exécution ultérieure peut donc utiliser des versions ou des contours différents. Les tests de chargement existants vérifient le cache simulé, pas une installation complète sur une nouvelle machine.

**Correction recommandée :** pour un rendu reproductible, préciser les versions effectivement testées et archiver ou dater la source des contours utilisée. Le README décrit déjà les étapes d’installation.

**Test à ajouter :** aucun test unitaire ne remplace une vérification d’installation dans un environnement propre.

## Sécurité

Je n’ai pas relevé de vulnérabilité évidente dans le périmètre examiné. Le serveur écoute sur `127.0.0.1` dans `main.py`, ce qui limite son exposition au poste local. Les champs de formulaire sont validés et les noms affichés dans le tableau sont échappés. Cette appréciation ne constitue pas un audit de sécurité exhaustif ; aucun secret n’a été consulté.

## État des tests

Les **29 tests passent**. Le rapport de couverture disponible indique **98 %** au total, dont 100 % pour `analysis.py` et `data_loader.py`. La couverture mesure l’exécution des lignes, pas la qualité des cas testés : les principaux ajouts utiles concernent les mutations incohérentes et les codes de commune vides.
