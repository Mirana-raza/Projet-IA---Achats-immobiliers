"""Tests de l'harmonisation geographique, avec des ventes fictives."""
import pandas as pd
import pytest
from analysis import harmonize_geography, commune_stats, simulate
from main import render, render_evolution


def sample():
    return pd.DataFrame({'id_mutation':['a','b','c','d'],
        'code_commune':['93059','93059','93066','78001'],
        'nom_commune':['Pierrefitte-sur-Seine','Pierrefitte-sur-Seine','Saint-Denis','Autre'],
        'type_local':['Appartement','Appartement','Appartement','Maison'],
        'prix_m2':[1000., 3000., 9000., 4000.]})


def contours(*codes):
    return {'type':'FeatureCollection','features':[{'type':'Feature','properties':{'code':c,'nom':c},'geometry':{'type':'Polygon','coordinates':[[[2,48],[2.1,48],[2.1,48.1],[2,48]]]}} for c in codes]}


def test_merge_keeps_all_sales_and_source():
    sales = sample()
    old = sales.copy(deep=True)
    merged = harmonize_geography(sales, contours('93066','78001'))
    pd.testing.assert_frame_equal(sales, old)
    assert merged.id_mutation.tolist() == old.id_mutation.tolist()
    assert merged.prix_m2.tolist() == old.prix_m2.tolist()
    assert merged.code_commune.tolist() == ['93066','93066','93066','78001']
    assert merged.nom_commune.tolist() == ['Saint-Denis']*3+['Autre']


def test_recalculate_median_from_individual_sales():
    stats = commune_stats(harmonize_geography(sample(), contours('93066','78001')), 'Appartement', 1)
    assert len(stats) == 1
    assert stats.iloc[0].ventes == 3
    assert stats.iloc[0].prix_m2 == 3000
    assert simulate(stats, 180000, 60).accessible.all()


@pytest.mark.parametrize('codes', [('93059','93066','78001'), ('78001',)])
def test_do_not_merge_without_appropriate_contours(codes):
    sales = sample()
    pd.testing.assert_frame_equal(harmonize_geography(sales, contours(*codes)), sales)


def test_render_uses_merged_statistics():
    page = render(sample(), contours('93066','78001'), budget=180000, min_sales=1)
    assert '1 zones classées avec contours sur 1 zones analysées' in page
    assert 'V0.5.3' in page


def test_evolution_chart_labels_are_signed(monkeypatch):
    """Les étiquettes du graphique d'évolution doivent correspondre aux valeurs signées (régression V0.5.2)."""
    s23 = pd.DataFrame({
        'id_mutation': ['a', 'b', 'c', 'd', 'e'],
        'code_commune': ['C01', 'C01', 'C02', 'C02', 'C03'],
        'nom_commune': ['Hausse1', 'Hausse1', 'Baisse1', 'Baisse1', 'Baisse2'],
        'type_local': ['Appartement'] * 5,
        'prix_m2': [2000., 2000., 4000., 4000., 3000.],
        'date_mutation': ['2023-06-01'] * 5,
    })
    s24 = pd.DataFrame({
        'id_mutation': ['f', 'g', 'h', 'i', 'j'],
        'code_commune': ['C01', 'C01', 'C02', 'C02', 'C03'],
        'nom_commune': ['Hausse1', 'Hausse1', 'Baisse1', 'Baisse1', 'Baisse2'],
        'type_local': ['Appartement'] * 5,
        'prix_m2': [3000., 3000., 3000., 3000., 1000.],
        'date_mutation': ['2024-06-01'] * 5,
    })
    geo = {
        'type': 'FeatureCollection',
        'features': [
            {'type': 'Feature', 'properties': {'code': c, 'nom': c},
             'geometry': {'type': 'Polygon', 'coordinates': [[[2, 48], [2.1, 48], [2.1, 48.1], [2, 48]]]}}
            for c in ['C01', 'C02', 'C03']
        ]
    }
    # Capturer les figures elles-mêmes, pas seulement la présence de chaînes dans le HTML.
    import main as app
    figures = []
    def capture_figure(fig, **kwargs):
        figures.append(fig)
        return ''
    monkeypatch.setattr(app, 'chart_html', capture_figure)
    page = render_evolution(s23, s24, geo, kind='Tous', min_sales=1)
    assert 'Évolution par zone' in page
    bar = figures[0]
    assert len(bar.data) == 1
    trace = bar.data[0]
    observed = {name: (float(value), label, color) for name, value, label, color
                in zip(trace.y, trace.x, trace.text, trace.marker.color)}
    assert len(trace.y) == len(trace.x) == len(trace.text) == len(trace.marker.color) == 3
    expected = {'Hausse1': (50.0, '+50,0\u00a0%', app.HAUSSE),
                'Baisse1': (-25.0, '-25,0\u00a0%', app.BAISSE),
                'Baisse2': (-200/3, '-66,7\u00a0%', app.BAISSE)}
    assert observed.keys() == expected.keys()
    for name, (value, label, color) in expected.items():
        assert observed[name][0] == pytest.approx(value)
        assert observed[name][1:] == (label, color)


def test_evolution_harmonization_consistency():
    """L'évolution doit utiliser le même référentiel géographique que le simulateur."""
    from analysis import evolution_stats
    # 2023 : 2 ventes Pierrefitte (93059) + 1 Saint-Denis (93066)
    s23 = pd.DataFrame({
        'id_mutation': ['a', 'b', 'c'],
        'code_commune': ['93059', '93059', '93066'],
        'nom_commune': ['Pierrefitte-sur-Seine', 'Pierrefitte-sur-Seine', 'Saint-Denis'],
        'type_local': ['Appartement', 'Appartement', 'Appartement'],
        'prix_m2': [2000., 3000., 4000.],
        'date_mutation': ['2023-06-01'] * 3,
    })
    # 2024 : 1 vente Saint-Denis (93066)
    s24 = pd.DataFrame({
        'id_mutation': ['d'],
        'code_commune': ['93066'],
        'nom_commune': ['Saint-Denis'],
        'type_local': ['Appartement'],
        'prix_m2': [3500.],
        'date_mutation': ['2024-06-01'],
    })
    geo = contours('93066', '78001')
    h23 = harmonize_geography(s23, geo)
    h24 = harmonize_geography(s24, geo)
    evo = evolution_stats(h23, h24, 'Appartement', 1)
    # Après harmonisation, les 3 ventes 2023 sont sous 93066 (Saint-Denis)
    assert len(evo) == 1
    assert evo.iloc[0].code_commune == '93066'
    assert evo.iloc[0].nom_commune == 'Saint-Denis'
    assert evo.iloc[0].ventes_2023 == 3  # Pierrefitte + Saint-Denis regroupés
    assert evo.iloc[0].ventes_2024 == 1
    # Médiane 2023 des 3 ventes : 2000, 3000, 4000 → 3000
    assert evo.iloc[0].prix_m2_2023 == 3000.0
    assert evo.iloc[0].prix_m2_2024 == 3500.0
    # Évolution : (3500 - 3000) / 3000 * 100 = 16.666...
    assert abs(evo.iloc[0].evolution_pct - 16.6667) < 0.01


def _evo_fixture(extra_codes=()):
    """Six zones : trois hausses, trois baisses ; contours éventuellement en plus."""
    names = ['Z1', 'Z2', 'Z3', 'Z4', 'Z5', 'Z6']
    p23 = [1000., 1000., 1000., 1000., 1000., 1000.]
    p24 = [1300., 900., 1100., 700., 1200., 800.]   # +30, -10, +10, -30, +20, -20
    def frame(prices, year):
        return pd.DataFrame({'id_mutation': [f'{year}{n}' for n in names],
                             'code_commune': names, 'nom_commune': names,
                             'type_local': ['Appartement'] * 6, 'prix_m2': prices,
                             'date_mutation': [f'{year}-06-01'] * 6})
    geo = {'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'properties': {'code': c, 'nom': c},
         'geometry': {'type': 'Polygon', 'coordinates': [[[2, 48], [2.1, 48], [2.1, 48.1], [2, 48]]]}}
        for c in [*names, *extra_codes]]}
    return frame(p23, '2023'), frame(p24, '2024'), geo


def _capture(monkeypatch):
    import main as app
    figures = []
    monkeypatch.setattr(app, 'chart_html', lambda fig, **kwargs: figures.append(fig) or '')
    return figures


def test_evolution_chart_is_globally_sorted(monkeypatch):
    """Avec plus de 20 zones, les 10 hausses et les 10 baisses forment une seule échelle triée
    (régression : les baisses apparaissaient au-dessus des hausses)."""
    codes = [f'Z{i:02d}' for i in range(25)]
    pct = list(range(-12, 13))                      # -12 % ... +12 %
    def frame(prices, year):
        return pd.DataFrame({'id_mutation': [f'{year}{c}' for c in codes], 'code_commune': codes,
                             'nom_commune': codes, 'type_local': ['Appartement'] * 25,
                             'prix_m2': prices, 'date_mutation': [f'{year}-06-01'] * 25})
    s23 = frame([1000.] * 25, '2023')
    s24 = frame([1000. * (1 + p / 100) for p in pct], '2024')
    geo = {'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'properties': {'code': c, 'nom': c},
         'geometry': {'type': 'Polygon', 'coordinates': [[[2, 48], [2.1, 48], [2.1, 48.1], [2, 48]]]}}
        for c in codes]}
    figures = _capture(monkeypatch)
    render_evolution(s23, s24, geo, kind='Tous', min_sales=1)
    values = [float(v) for v in figures[0].data[0].x]
    assert len(values) == 20
    assert values == sorted(values)
    assert values[0] == pytest.approx(-12) and values[-1] == pytest.approx(12)


def test_evolution_map_shows_non_comparable_zones_in_grey(monkeypatch):
    """Les contours sans évolution calculable sont tracés en gris, conformément à la légende."""
    s23, s24, geo = _evo_fixture(extra_codes=('SANS_VENTE',))
    figures = _capture(monkeypatch)
    page = render_evolution(s23, s24, geo, kind='Tous', min_sales=1)
    import main as app
    mapfig = figures[1]
    choro = [t for t in mapfig.data if t.type == 'choropleth']
    assert len(choro) == 1                       # contours intégrés une seule fois dans la page
    trace = choro[0]
    locations = list(trace.locations)
    assert sorted(locations) == sorted(['SANS_VENTE', 'Z1', 'Z2', 'Z3', 'Z4', 'Z5', 'Z6'])
    i = locations.index('SANS_VENTE')
    assert trace.z[i] == trace.zmin             # valeur réservée au gris
    assert trace.colorscale[0][1] == app.SANS_DONNEES
    assert 'Pas assez de ventes' in trace.text[i]
    assert all(trace.z[locations.index(c)] > trace.zmin for c in ('Z1', 'Z4'))
    assert 'Pas assez de ventes pour comparer' in page


def test_evolution_map_without_missing_zone_has_no_grey(monkeypatch):
    import main as app
    s23, s24, geo = _evo_fixture()
    figures = _capture(monkeypatch)
    render_evolution(s23, s24, geo, kind='Tous', min_sales=1)
    trace = figures[1].data[0]
    assert len(figures[1].data) == 1 and trace.zmin == -1
    assert trace.colorscale[0][1] != app.SANS_DONNEES


def test_evolution_chart_excludes_fragile_zones(monkeypatch):
    """Le graphique ne montre que les zones d'au moins SEUIL_FRAGILE ventes par an ;
    les zones fragiles restent dans le tableau, marquées « peu de ventes »."""
    import main as app
    rows23, rows24 = [], []
    # 'SOLIDE' : 12 ventes par an, +10 % ; 'FRAGILE' : 5 ventes par an, +60 %.
    for code, n, p23, p24 in [('SOLIDE', 12, 1000., 1100.), ('FRAGILE', 5, 1000., 1600.)]:
        for i in range(n):
            rows23.append((f'a{code}{i}', code, p23))
            rows24.append((f'b{code}{i}', code, p24))
    def frame(rows, year):
        return pd.DataFrame({'id_mutation': [r[0] for r in rows], 'code_commune': [r[1] for r in rows],
                             'nom_commune': [r[1] for r in rows], 'type_local': ['Maison'] * len(rows),
                             'prix_m2': [r[2] for r in rows], 'date_mutation': [f'{year}-06-01'] * len(rows)})
    geo = {'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'properties': {'code': c, 'nom': c},
         'geometry': {'type': 'Polygon', 'coordinates': [[[2, 48], [2.1, 48], [2.1, 48.1], [2, 48]]]}}
        for c in ('SOLIDE', 'FRAGILE')]}
    figures = _capture(monkeypatch)
    page = render_evolution(frame(rows23, '2023'), frame(rows24, '2024'), geo, kind='Tous', min_sales=5)
    assert list(figures[0].data[0].y) == ['SOLIDE']
    assert '1 zone(s) comptent moins de 10 ventes' in page
    assert 'peu de ventes</span>' in page
    assert app.SEUIL_FRAGILE == 10


def test_results_table_is_sortable_with_raw_values():
    """Les cellules portent la valeur brute (data-v) utilisée par le tri côté navigateur."""
    page = render(sample(), contours('93066', '78001'), budget=180000, min_sales=1)
    assert '<table id="zones-table" class="sortable">' in page
    assert 'data-type="num" aria-sort="ascending"><button type="button">Coût estimé' in page
    assert 'data-v="180000.0">180\u202f000 €</td>' in page
    assert 'data-filter="zones-table"' in page
