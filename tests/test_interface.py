"""Tests des repères géographiques et des aides à la lecture pour l'acheteur."""
from types import SimpleNamespace
import pandas as pd
import main as app
from geography import departement_overlay, geo_bounds


def square(code, x, y, size=0.1, nom=None):
    return {'type': 'Feature', 'properties': {'code': code, 'nom': nom or code},
            'geometry': {'type': 'Polygon', 'coordinates': [[[x, y], [x + size, y], [x + size, y + size],
                                                             [x, y + size], [x, y]]]}}


def test_departements_are_merged_into_one_outline_each():
    """Deux communes voisines du 78 forment un seul contour ; le 92 a son propre contour."""
    geo = {'type': 'FeatureCollection', 'features': [
        square('78001', 2.0, 48.8), square('78002', 2.1, 48.8), square('92001', 2.3, 48.8)]}
    overlay = departement_overlay(geo)
    assert overlay['lon'].count(None) == 2          # un anneau par département
    labels = {code: text for code, text, _, _ in overlay['labels']}
    assert labels == {'78': 'Yvelines', '92': '92'}  # numéro seul en petite couronne
    assert departement_overlay(geo) is overlay      # calcul mis en cache


def test_codes_outside_ile_de_france_give_no_landmarks():
    geo = {'type': 'FeatureCollection', 'features': [square('D00', 2.0, 48.8), square('13001', 5, 43)]}
    assert departement_overlay(geo)['labels'] == []
    assert app.landmarks_legend(geo) == ''


def test_map_has_department_outline_and_labels():
    geo = {'type': 'FeatureCollection', 'features': [square('75101', 2.3, 48.85, .02), square('93001', 2.4, 48.9)]}
    fig = app.geo_map(geo, ['75101'], [1], ['x'], [[0, 'red'], [1, 'blue']], 0, 1, ['93001'], ['y'])
    kinds = [t.type for t in fig.data]
    assert kinds == ['choropleth', 'scattergeo', 'scattergeo']
    assert list(fig.data[0].locations) == ['93001', '75101']
    assert fig.data[0].z[0] == fig.data[0].zmin and fig.data[0].z[1] == 1
    assert '<b>Paris</b>' in fig.data[2].text and '<b>93</b>' in fig.data[2].text
    assert 'Limite de département' in app.landmarks_legend(geo)


def test_budget_phrase_speaks_to_the_buyer():
    ok = SimpleNamespace(accessible=True, prix_m2=4000., cout_estime=240000.)
    ko = SimpleNamespace(accessible=False, prix_m2=5000., cout_estime=284600.)
    assert app.budget_phrase(ok, 250000) == 'Dans votre budget : environ 62 m² ici'
    assert app.budget_phrase(ko, 250000) == 'Hors budget : il manque environ 35\u202f000 €'
    assert app.surface_possible(0, 250000) == 0


def test_advanced_option_is_folded_by_default():
    sales = pd.DataFrame({'id_mutation': ['a'], 'code_commune': ['78001'], 'nom_commune': ['X'],
                          'type_local': ['Appartement'], 'prix_m2': [4000.]})
    geo = {'type': 'FeatureCollection', 'features': [square('78001', 2.0, 48.8)]}
    page = app.render(sales, geo, budget=250000, min_sales=1)
    assert '<details open><summary>Options avancées' in page      # ouvert si le seuil a été modifié
    assert 'Surface pour votre budget' in page and 'data-v="62">62 m²</td>' in page
    page5 = app.render(pd.concat([sales] * 5, ignore_index=True).assign(id_mutation=list('abcde')),
                       geo, budget=250000, min_sales=5)
    assert '<details><summary>Options avancées' in page5
    assert 'class="menu"' in page5 and 'class="band"' in page5


def _no_server(monkeypatch):
    """Échoue si un serveur est lancé : --check doit se terminer seul."""
    from unittest.mock import Mock
    server = Mock(side_effect=AssertionError('--check ne doit pas lancer de serveur'))
    monkeypatch.setattr(app, 'ThreadingHTTPServer', server)
    monkeypatch.setattr(app.webbrowser, 'open', Mock(side_effect=AssertionError('pas de navigateur')))


def test_check_demo_ends_by_itself(monkeypatch, capsys):
    _no_server(monkeypatch)
    monkeypatch.setattr('sys.argv', ['main.py', '--demo', '--check'])
    app.main()
    out = capsys.readouterr().out
    assert 'Ventes 2024 retenues : 168' in out
    assert 'zones comparables' in out
    assert out.strip().endswith('VÉRIFICATION RÉUSSIE')


def test_check_real_mode_with_2023_unavailable(monkeypatch, capsys):
    """Mode réel simulé : 2024 chargé, 2023 en échec ; la vérification réussit quand même."""
    from unittest.mock import Mock
    from demo import demo_data
    _no_server(monkeypatch)
    raw, geo = demo_data()
    monkeypatch.setattr(app, 'load_real', Mock(side_effect=[(raw, geo), OSError('2023 indisponible')]))
    monkeypatch.setattr('sys.argv', ['main.py', '--check'])
    app.main()
    out = capsys.readouterr().out
    assert 'Mode : réel (DVF)' in out
    assert 'Ventes 2023 retenues : indisponibles' in out
    assert 'VÉRIFICATION RÉUSSIE' in out


def test_check_fails_loudly_without_data(monkeypatch):
    import pytest
    from unittest.mock import Mock
    _no_server(monkeypatch)
    monkeypatch.setattr(app, 'load_real', Mock(side_effect=OSError('hors ligne')))
    monkeypatch.setattr('sys.argv', ['main.py', '--check'])
    with pytest.raises(SystemExit, match='Impossible de charger'):
        app.main()


def test_labels_without_halo_on_older_plotly(monkeypatch):
    """Si la version de Plotly ne connaît pas le halo (textfont.shadow), la carte reste générée."""
    real = app.go.Scattergeo
    def old_plotly(*args, **kwargs):
        if 'shadow' in kwargs.get('textfont', {}):
            raise ValueError("Invalid property specified: 'shadow'")
        return real(*args, **kwargs)
    monkeypatch.setattr(app.go, 'Scattergeo', old_plotly)
    geo = {'type': 'FeatureCollection', 'features': [square('78001', 2.0, 48.8)]}
    fig = app.geo_map(geo, ['78001'], [1], ['x'], [[0, 'red'], [1, 'blue']], 0, 1)
    assert '<b>Yvelines</b>' in fig.data[-1].text



def test_lighten_geojson_keeps_codes_and_reduces_size():
    import json
    from geography import lighten_geojson
    ring = [[2 + i * 1e-6, 48.0] for i in range(200)] + [[2.0002, 48.1], [2.0, 48.1], [2.0, 48.0]]
    geo = {'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'properties': {'code': '78001', 'nom': 'X', 'population': 12},
         'geometry': {'type': 'Polygon', 'coordinates': [ring]}},
        {'type': 'Feature', 'properties': {'code': '78002', 'nom': 'Y'}, 'geometry': None}]}
    light = lighten_geojson(geo)
    assert [f['properties'] for f in light['features']] == [{'code': '78001', 'nom': 'X'}, {'code': '78002', 'nom': 'Y'}]
    assert len(json.dumps(light)) < len(json.dumps(geo)) / 3
    assert light['features'][1]['geometry'] is None          # géométrie invalide gardée telle quelle
    assert geo['features'][0]['properties']['population'] == 12   # source non modifiée



def test_geo_bounds_returns_correct_extent():
    """geo_bounds calcule l'emprise des contours."""
    geo = {'type': 'FeatureCollection', 'features': [
        square('78001', 2.0, 48.8, .1), square('92001', 2.3, 48.9, .2)]}
    bounds = geo_bounds(geo)
    assert bounds == (2.0, 48.8, 2.5, 49.1)
    assert geo_bounds({'type': 'FeatureCollection', 'features': []}) is None


def test_geo_bounds_skips_bad_geometry():
    """Une feature sans géométrie n'empêche pas le calcul."""
    geo = {'type': 'FeatureCollection', 'features': [
        square('78001', 2.0, 48.8), {'type': 'Feature', 'properties': {'code': 'x'}, 'geometry': None}]}
    assert geo_bounds(geo) == (2.0, 48.8, 2.1, 48.9)


def test_geo_map_uses_fixed_bounds_not_fitbounds():
    """geo_map ne doit pas utiliser fitbounds et doit définir lonaxis.range et lataxis.range."""
    geo = {'type': 'FeatureCollection', 'features': [square('75101', 2.3, 48.85, .02), square('93001', 2.4, 48.9)]}
    fig = app.geo_map(geo, ['75101'], [1], ['x'], [[0, 'red'], [1, 'blue']], 0, 1, ['93001'], ['y'])
    geos = fig.layout.geo
    assert geos.fitbounds is None or geos.fitbounds is False
    assert geos.lonaxis.range is not None
    assert geos.lataxis.range is not None
    assert len(geos.lonaxis.range) == 2
    assert len(geos.lataxis.range) == 2


def test_no_scrollzoom_in_generated_page():
    """La molette ne doit plus zoomer la carte : scrollZoom ne doit pas être true."""
    geo = {'type': 'FeatureCollection', 'features': [square('75101', 2.3, 48.85, .02)]}
    sales = pd.DataFrame({'id_mutation': ['a'], 'code_commune': ['75101'], 'nom_commune': ['Paris 1er'],
                          'type_local': ['Appartement'], 'prix_m2': [4000.]})
    page = app.render(sales, geo, budget=250000, min_sales=1)
    assert '"scrollZoom": true' not in page
    assert '"scrollZoom": false' in page


def test_lighten_geojson_drops_global_paris_when_arrondissements_exist():
    from geography import lighten_geojson
    with_arr = {'type': 'FeatureCollection', 'features': [
        square('75056', 2.25, 48.8, .2, 'Paris'), square('75101', 2.3, 48.85, .02), square('92001', 2.1, 48.8)]}
    assert [f['properties']['code'] for f in lighten_geojson(with_arr)['features']] == ['75101', '92001']
    alone = {'type': 'FeatureCollection', 'features': [square('75056', 2.25, 48.8, .2, 'Paris')]}
    assert [f['properties']['code'] for f in lighten_geojson(alone)['features']] == ['75056']


def _page_minimale():
    sales = pd.DataFrame({'id_mutation': ['a'], 'code_commune': ['78001'], 'nom_commune': ['X'],
                          'type_local': ['Appartement'], 'prix_m2': [4000.]})
    geo = {'type': 'FeatureCollection', 'features': [square('78001', 2.0, 48.8)]}
    return app.render(sales, geo, budget=250000, min_sales=1)


def test_tables_scroll_natively_after_a_click():
    """Tableau bloqué par défaut (la molette fait défiler la page), défilable après un clic,
    sans interception de la molette en JavaScript (défilement natif, donc fluide)."""
    page = _page_minimale()
    assert '.scroll { max-height: 652px; overflow: hidden;' in page
    assert '.scroll.actif { overflow: auto;' in page
    assert "classList.add('actif')" in page and "classList.remove('actif')" in page
    assert "addEventListener('wheel'" not in page


def test_bar_charts_have_no_toolbar_but_maps_do():
    page = _page_minimale()
    assert '"displayModeBar": false' in page
    fig = app.geo_map({'type': 'FeatureCollection', 'features': [square('78001', 2.0, 48.8)]},
                      ['78001'], [1], ['x'], [[0, 'red'], [1, 'blue']], 0, 1)
    assert 'displayModeBar' not in app.chart_html(fig, zoom=False)
