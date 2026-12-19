"""Jeu de démonstration entièrement fictif, sans prix ni contours réels."""
import pandas as pd

def _generate(year, bases, step):
    """Generate fictional sales for one year. step is the price increment per j."""
    rows = []
    for i, base in enumerate(bases):
        code = f'D{i:02d}'
        name = f'Zone fictive {chr(65+i)}'
        for kind, kind_factor in [('Appartement', 1), ('Maison', 0.88)]:
            for j in range(7):
                size = 45 + j * 10
                price_factor = 0.91 + j * step
                rows.append(dict(
                    id_mutation=f'{code}-{kind}-{j}',
                    date_mutation=f'{year}-06-01',
                    nature_mutation='Vente',
                    valeur_fonciere=size * base * kind_factor * price_factor,
                    code_commune=code,
                    nom_commune=name,
                    type_local=kind,
                    surface_reelle_bati=size))
    return rows

def demo_data():
    """Return 2024 demo data (168 sales, 12 zones) — identical to V0.4."""
    bases = [2600, 3400, 3900, 4700, 5500, 7000, 9200, 11000, 4300, 3100, 6100, 3800]
    features = []
    for i, base in enumerate(bases):
        code = f'D{i:02d}'
        name = f'Zone fictive {chr(65+i)}'
        x, y = 1.75 + (i % 4) * 0.25, 48.48 + (i // 4) * 0.20
        ring = [[x, y], [x + 0.23, y], [x + 0.23, y + 0.18], [x, y + 0.18], [x, y]]
        features.append({'type': 'Feature', 'properties': {'code': code, 'nom': name},
                         'geometry': {'type': 'Polygon', 'coordinates': [ring]}})
    rows = _generate('2024', bases, 0.03)
    return pd.DataFrame(rows), {'type': 'FeatureCollection', 'features': features}

def demo_data_2023():
    """Return 2023 demo data with slightly different prices for evolution."""
    bases = [2500, 3300, 3800, 4600, 5400, 6800, 9000, 10800, 4200, 3000, 6000, 3700]
    rows = _generate('2023', bases, 0.025)
    return pd.DataFrame(rows)
