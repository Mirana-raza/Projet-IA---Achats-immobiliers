# V0.3 — Qualité des données

## Diagnostic initial (audit local du 16 décembre 2026)

- 420 550 lignes, 160 860 mutations distinctes, 105 043 retenues ; 55 817 exclues.
- Première règle non satisfaite : 39 467 sans logement, 8 815 plusieurs lignes de logement, 1 403 autre type de local, 82 code commune absent/non unique, 48 valeur foncière absente/non unique, 5 996 nature hors Vente/incohérente, 6 prix/surface non positifs ou non finis.
- 0 identifiant dupliqué après nettoyage (audit initial). Ce contrôle ne prouve pas l'absence de biais.
- Le scénario P1–P99 par type conserve 102 939 ventes ; les résultats pour un appartement de 60 m² à 250 000 € passent de 375/495 à 374/495 (seuil 5). Pour une maison de 80 m² à 100 000 €, ils passent de 3/834 à 1/825. À seuil 10, aucun résultat pour ce dernier scénario dans les deux échantillons.

## Décisions de projet (non imposées par le professeur)

Conserver le nettoyage prudent et la médiane, ainsi que les valeurs extrêmes positives. Les ventes atypiques peuvent ne pas représenter le marché ordinaire ; leur contexte n'a pas été vérifié. Le seuil 5 reste réglable et les petits échantillons sont signalés dans la méthode. Les essais à 10 et 20 ventes sont recommandés en cas de faible nombre de ventes ou de résultats fragiles. Les prix de mutation peuvent inclure des dépendances ou d'autres éléments ; ce n'est pas une expertise immobilière. Les exclusions de mutations complexes peuvent introduire un biais.

## Harmonisation géographique

Les ventes 2024 de Pierrefitte-sur-Seine (93059) sont rattachées à Saint-Denis (93066) seulement lorsque le contour ancien est absent et le contour de Saint-Denis présent. La médiane est recalculée sur les transactions individuelles, jamais sur les médianes de communes. Le code de nettoyage, les fichiers sources, les identifiants et les prix ne changent pas. La fusion est entrée en vigueur le 1er janvier 2025 : [INSEE](https://www.insee.fr/fr/metadonnees/geographie/commune-deleguee/93059-pierrefitte-sur-seine). Les contours sont ceux de la copie locale de l'API Geo, pas nécessairement les contours de 2024.

## Validation

29 tests réussis dans l'environnement de développement sur données fictives et téléchargements simulés. Le contrôle des données réelles reste à réaliser sur le PC de l'étudiante avec `py verifier_v03.py`. Vérifier ensuite la carte et les scénarios dans le navigateur. Les chiffres ci-dessus décrivent l'état avant harmonisation et ne doivent pas être présentés comme les résultats définitifs de la V0.3.
