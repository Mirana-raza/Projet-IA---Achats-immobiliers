"""Tests complémentaires : téléchargements simulés et serveur local."""
import json
from io import BytesIO
from unittest.mock import Mock
import pandas as pd
import pytest
import requests
import data_loader as dl
import main as app
from analysis import clean_sales, commune_stats
from demo import demo_data


def test_invalid_statistics_parameters():
    with pytest.raises(ValueError):
        commune_stats(clean_sales(demo_data()[0]), 'Inconnu')


def test_download_and_cache(tmp_path, monkeypatch):
    response = Mock()
    response.__enter__ = Mock(return_value=response)
    response.__exit__ = Mock(return_value=False)
    response.iter_content.return_value = [b'abc', b'def']
    get = Mock(return_value=response)
    monkeypatch.setattr(dl.requests, 'get', get)
    path = tmp_path / 'cache' / 'source.csv'
    dl.download('https://example.invalid/data', path)
    assert path.read_bytes() == b'abcdef'
    assert not path.with_suffix('.csv.part').exists()
    dl.download('https://example.invalid/data', path)
    assert get.call_count == 1
    response.raise_for_status.assert_called_once()


def test_download_failure(tmp_path, monkeypatch):
    response = Mock()
    response.__enter__ = Mock(return_value=response)
    response.__exit__ = Mock(return_value=False)
    response.iter_content.side_effect = requests.ConnectionError('Connexion interrompue')
    monkeypatch.setattr(dl.requests, 'get', Mock(return_value=response))
    path = tmp_path / 'source.csv'
    with pytest.raises(requests.ConnectionError):
        dl.download('https://example.invalid/data', path)
    assert not path.exists()
    assert not path.with_suffix('.csv.part').exists()


@pytest.mark.parametrize('valid', [True, False])
def test_load_cached_data(tmp_path, monkeypatch, valid):
    monkeypatch.setattr(dl, 'DATA', tmp_path)
    monkeypatch.setattr(dl, 'DEPARTEMENTS', ('75', '78'))
    raw, geo = demo_data()
    for dep in dl.DEPARTEMENTS:
        raw.iloc[:1][[c for c in dl.COLS if c in raw]].to_csv(tmp_path / f'{dep}.csv.gz', index=False)
    (tmp_path / 'communes.geojson').write_text(json.dumps(geo if valid else {'type': 'FeatureCollection', 'features': []}), encoding='utf-8')
    get = Mock(side_effect=AssertionError('Aucun réseau attendu'))
    monkeypatch.setattr(dl.requests, 'get', get)
    if valid:
        loaded, contours = dl.load_real()
        assert len(loaded) == 2
        assert contours == geo
        assert loaded.code_commune.dtype == object or pd.api.types.is_string_dtype(loaded.code_commune)
    else:
        with pytest.raises(ValueError, match='Contours'):
            dl.load_real()
    get.assert_not_called()


@pytest.mark.parametrize('path, expected', [('/?budget=300000&surface=50&kind=Maison&min_sales=5', 'name="budget"'), ('/?budget=-1', 'Paramètres invalides'), ('/favicon.ico', None)])
def test_http_handler(path, expected):
    raw, geo = demo_data()
    handler_type = app.make_handler(clean_sales(raw), geo, True)
    handler = object.__new__(handler_type)
    handler.path = path
    handler.wfile = BytesIO()
    handler.send_response = Mock()
    handler.send_header = Mock()
    handler.end_headers = Mock()
    handler.send_error = Mock()
    handler.do_GET()
    if expected is None:
        handler.send_error.assert_called_once_with(404)
    else:
        handler.send_response.assert_called_once_with(200)
        assert expected in handler.wfile.getvalue().decode('utf-8')


def test_main_demo(monkeypatch):
    monkeypatch.setattr('sys.argv', ['main.py', '--demo', '--no-browser'])
    server = Mock()
    monkeypatch.setattr(app, 'ThreadingHTTPServer', Mock(return_value=server))
    app.main()
    server.serve_forever.assert_called_once()
    server.server_close.assert_called_once()


def test_main_network_error(monkeypatch):
    monkeypatch.setattr('sys.argv', ['main.py'])
    monkeypatch.setattr(app, 'load_real', Mock(side_effect=RuntimeError('Hors ligne')))
    with pytest.raises(SystemExit, match='Impossible de charger'):
        app.main()


def test_main_2023_unavailable(monkeypatch, capsys):
    """Le serveur réel reste fonctionnel si le chargement 2023 échoue."""
    monkeypatch.setattr('sys.argv', ['main.py', '--no-browser'])
    raw, geo = demo_data()
    loader = Mock(side_effect=[(raw, geo), requests.ConnectionError('2023 indisponible')])
    monkeypatch.setattr(app, 'load_real', loader)
    server = Mock()
    factory = Mock(return_value=server)
    monkeypatch.setattr(app, 'ThreadingHTTPServer', factory)
    app.main()
    assert [call.args for call in loader.call_args_list] == [('2024',), ('2023',)]
    server.serve_forever.assert_called_once()
    server.server_close.assert_called_once()
    assert 'données 2023 indisponibles' in capsys.readouterr().out
    # La route HTTP du simulateur doit aussi afficher l'avertissement.
    handler_type = factory.call_args.args[1]
    handler = object.__new__(handler_type)
    handler.path = '/'
    handler.wfile = BytesIO()
    handler.send_response = Mock()
    handler.send_header = Mock()
    handler.end_headers = Mock()
    handler.do_GET()
    handler.send_response.assert_called_once_with(200)
    page = handler.wfile.getvalue().decode('utf-8')
    assert 'Données 2023 indisponibles' in page
    assert 'Calculé sur 168 ventes 2024' in page
    assert 'MODE DÉMONSTRATION' not in page
