"""Traitements immobiliers : une observation prudente par mutation."""
import numpy as np
import pandas as pd

TYPES = ('Appartement','Maison')

def clean_sales(raw, year='2024'):
    """Filter sales for a given year (default 2024)."""
    d = raw.copy()
    d = d[d.id_mutation.notna() & d.id_mutation.astype(str).str.strip().ne('')]
    for c in ('valeur_fonciere','surface_reelle_bati'):
        d[c] = pd.to_numeric(d[c], errors='coerce')
    # Examiner toutes les lignes avant de filtrer les logements.
    # DVF répète parfois un même logement sur plusieurs lignes (une par nature de terrain
    # de la parcelle : sol, jardin, etc.). Si les colonnes de détail sont disponibles,
    # on dédoublonne ces lignes identiques avant de compter les logements par mutation.
    if 'nombre_pieces_principales' in d.columns and 'id_parcelle' in d.columns:
        dup_cols = ['id_mutation','type_local','surface_reelle_bati',
                    'nombre_pieces_principales','id_parcelle']
        d = d.drop_duplicates(subset=dup_cols, keep='first').reset_index(drop=True)
    residential = d.type_local.isin(TYPES)
    g = d.groupby('id_mutation', sort=False)
    counts = residential.groupby(d.id_mutation).sum()
    mixed = (~d.type_local.fillna('').isin(['','Appartement','Maison','Dépendance'])).groupby(d.id_mutation).any()
    valid = (counts.eq(1) & ~mixed & g.code_commune.nunique().eq(1)
             & g.valeur_fonciere.nunique().eq(1)
             & g.nature_mutation.agg('first').eq('Vente')
             & g.nature_mutation.nunique().eq(1))
    ids = valid[valid].index
    s = d[residential & d.id_mutation.isin(ids)].copy()
    s = s[s.date_mutation.astype(str).str.startswith(f'{year}-') & s.code_commune.notna() & s.code_commune.astype(str).str.strip().ne('') & s.nom_commune.notna()]
    s = s[np.isfinite(s.valeur_fonciere) & np.isfinite(s.surface_reelle_bati) & (s.valeur_fonciere > 0) & (s.surface_reelle_bati > 0)]
    s['prix_m2'] = s.valeur_fonciere / s.surface_reelle_bati
    s = s[np.isfinite(s.prix_m2)]
    return s.reset_index(drop=True)

def harmonize_geography(sales, geo):
    """Align 2024 sales with the supplied contours, without changing source data.

    Pierrefitte-sur-Seine (93059) joined Saint-Denis (93066) on 2025-01-01.
    Only apply the mapping when the supplied geography has the new contour
    and no separate old contour. Aggregate individual sales afterwards.
    """
    codes = {str(f.get('properties', {}).get('code', '')) for f in geo['features']}
    if '93059' in codes or '93066' not in codes:
        return sales.copy()
    result = sales.copy()
    old = result.code_commune.eq('93059')
    result.loc[old, 'code_commune'] = '93066'
    result.loc[result.code_commune.eq('93066'), 'nom_commune'] = 'Saint-Denis'
    return result

def commune_stats(sales, kind='Tous', min_sales=5):
    if kind not in (*TYPES,'Tous') or min_sales < 1:
        raise ValueError('Paramètres invalides.')
    d = sales if kind == 'Tous' else sales[sales.type_local.eq(kind)]
    a = d.groupby('code_commune', as_index=False).agg(nom_commune=('nom_commune','first'), ventes=('id_mutation','size'), prix_m2=('prix_m2','median'))
    return a[a.ventes >= min_sales].sort_values(['prix_m2','code_commune'], ascending=[False,True]).reset_index(drop=True)

def simulate(stats, budget, surface):
    if not np.isfinite(budget) or not np.isfinite(surface) or budget <= 0 or surface <= 0:
        raise ValueError('Budget et surface doivent être des nombres positifs.')
    a = stats.copy()
    a['cout_estime'] = a.prix_m2 * surface
    a['marge'] = budget - a.cout_estime
    a['accessible'] = a.marge >= 0
    return a.sort_values(['cout_estime','code_commune']).reset_index(drop=True)

def evolution_stats(sales_2023, sales_2024, kind='Tous', min_sales=5):
    """Compare median prices between two years for communes present in both.

    Returns a DataFrame with evolution percentage, or empty if no commune
    meets the threshold for both years.
    """
    if kind not in (*TYPES, 'Tous'):
        raise ValueError('Type invalide.')
    d23 = sales_2023 if kind == 'Tous' else sales_2023[sales_2023.type_local.eq(kind)]
    d24 = sales_2024 if kind == 'Tous' else sales_2024[sales_2024.type_local.eq(kind)]
    stats23 = d23.groupby('code_commune', as_index=False).agg(
        nom_commune=('nom_commune', 'first'),
        ventes_2023=('id_mutation', 'size'),
        prix_m2_2023=('prix_m2', 'median'))
    stats24 = d24.groupby('code_commune', as_index=False).agg(
        ventes_2024=('id_mutation', 'size'),
        prix_m2_2024=('prix_m2', 'median'))
    merged = stats23.merge(stats24, on='code_commune', how='inner')
    merged = merged[(merged.ventes_2023 >= min_sales) & (merged.ventes_2024 >= min_sales)]
    if merged.empty:
        return pd.DataFrame(columns=['code_commune', 'nom_commune', 'ventes_2023',
                                     'ventes_2024', 'prix_m2_2023', 'prix_m2_2024',
                                     'evolution_pct'])
    merged['evolution_pct'] = np.where(
        merged.prix_m2_2023 > 0,
        (merged.prix_m2_2024 - merged.prix_m2_2023) / merged.prix_m2_2023 * 100,
        np.nan)
    return merged.sort_values('evolution_pct', ascending=False).reset_index(drop=True)
