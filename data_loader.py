"""Téléchargement des sources publiques et conservation d'une copie locale."""
from pathlib import Path
import json
import requests
import pandas as pd

BASE = Path(__file__).resolve().parent
DATA = BASE / 'data'
DEPARTEMENTS = ('75','77','78','91','92','93','94','95')
DVF = 'https://files.data.gouv.fr/geo-dvf/latest/csv/{year}/departements/{dep}.csv.gz'
GEO = 'https://geo.api.gouv.fr/communes?codeRegion=11&type=arrondissement-municipal,commune-actuelle&format=geojson&geometry=contour'
COLS = ['id_mutation','date_mutation','nature_mutation','valeur_fonciere','code_commune','nom_commune','type_local','surface_reelle_bati','nombre_pieces_principales','id_parcelle']

def download(url, path):
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.part')
    print(f'Téléchargement : {url}', flush=True)
    try:
        with requests.get(url, stream=True, timeout=(15,120)) as r:
            r.raise_for_status()
            with temp.open('wb') as f:
                for chunk in r.iter_content(1024*1024):
                    f.write(chunk)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)

def load_real(year='2024'):
    """Load DVF data for a given year (default 2024)."""
    frames = []
    for dep in DEPARTEMENTS:
        suffix = f'_{year}.csv.gz' if year != '2024' else '.csv.gz'
        path = DATA / f'{dep}{suffix}'
        download(DVF.format(year=year, dep=dep), path)
        frames.append(pd.read_csv(path, usecols=lambda c: c in COLS, dtype={'code_commune':str,'id_mutation':str}, low_memory=False))
    path = DATA / 'communes.geojson'
    download(GEO, path)
    geo = json.loads(path.read_text(encoding='utf-8'))
    if geo.get('type') != 'FeatureCollection' or not geo.get('features'):
        raise ValueError('Contours géographiques invalides.')
    return pd.concat(frames, ignore_index=True), geo

def load_both_years():
    """Load DVF data for 2023 and 2024, return (raw_2023, raw_2024, geo)."""
    raw_2024, geo = load_real('2024')
    raw_2023, _ = load_real('2023')
    return raw_2023, raw_2024, geo
