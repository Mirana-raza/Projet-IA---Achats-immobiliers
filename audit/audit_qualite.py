"""Audit complementaire V0.3 : diagnostic uniquement, sans changement des regles."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # racine du projet
import numpy as np
import pandas as pd
from analysis import TYPES, clean_sales, commune_stats, simulate
from data_loader import load_real


def audit(raw, geo):
    sales = clean_sales(raw)
    d = raw.copy()
    valid_id = d.id_mutation.notna() & d.id_mutation.astype(str).str.strip().ne('')
    print('=== 1. MOTIFS D EXCLUSION (premiere regle non satisfaite) ===')
    print('Lignes sans identifiant exploitable :', int((~valid_id).sum()))
    d = d[valid_id].copy()
    for c in ('valeur_fonciere', 'surface_reelle_bati'):
        d[c] = pd.to_numeric(d[c], errors='coerce')
    g = d.groupby('id_mutation', sort=False)
    residential = d.type_local.isin(TYPES)
    counts = residential.groupby(d.id_mutation).sum()
    mixed = (~d.type_local.fillna('').isin(['', *TYPES, 'D\u00e9pendance'])).groupby(d.id_mutation).any()
    remaining = pd.Series(True, index=counts.index)
    def rule(label, passed):
        nonlocal remaining
        passed = passed.reindex(remaining.index, fill_value=False).fillna(False).astype(bool)
        n = int((remaining & ~passed).sum())
        remaining = remaining & passed
        print(f'{label:<50} {n:>9,}')
    rule('Aucun logement', counts.gt(0))
    rule('Plusieurs lignes de logement', counts.eq(1))
    rule('Autre type de local dans la mutation', ~mixed)
    rule('Code commune non unique ou absent', g.code_commune.nunique().eq(1))
    rule('Valeur fonciere non unique ou absente', g.valeur_fonciere.nunique().eq(1))
    rule('Nature de mutation hors Vente ou incoherente', g.nature_mutation.agg('first').eq('Vente') & g.nature_mutation.nunique().eq(1))
    s = d[residential & d.id_mutation.isin(remaining[remaining].index)].copy().set_index('id_mutation')
    rule('Date hors 2024 ou commune manquante', s.date_mutation.astype(str).str.startswith('2024-') & s.code_commune.notna() & s.nom_commune.notna())
    rule('Prix ou surface non positifs ou non finis', np.isfinite(s.valeur_fonciere) & np.isfinite(s.surface_reelle_bati) & s.valeur_fonciere.gt(0) & s.surface_reelle_bati.gt(0))
    with np.errstate(divide='ignore', invalid='ignore', over='ignore'):
        rule('Prix au m2 non fini', np.isfinite(s.valeur_fonciere / s.surface_reelle_bati))
    kept = set(remaining[remaining].index)
    expected = set(sales.id_mutation)
    if kept != expected or len(sales) != len(expected):
        raise RuntimeError('Le diagnostic ne reproduit pas clean_sales : verifier les regles.')
    print(f'Mutations exploitables avant selection : {len(remaining):,}')
    print(f'Mutations exclues : {len(remaining)-len(kept):,}')
    print(f'Mutations retenues : {len(kept):,}')
    print('Concordance avec clean_sales : OK')
    print('\n=== 2. PRIX EXTREMES : 5 PLUS BAS ET 5 PLUS HAUTS PAR TYPE ===')
    for kind in TYPES:
        sub = sales[sales.type_local.eq(kind)]
        print('\n'+kind)
        cols = ['nom_commune','valeur_fonciere','surface_reelle_bati','prix_m2']
        for label, rows in [('Plus bas', sub.nsmallest(5,'prix_m2')), ('Plus hauts', sub.nlargest(5,'prix_m2'))]:
            print(label)
            print(rows[cols].to_string(index=False, float_format=lambda x:f'{x:.6f}'))
    print('\n=== 3. SENSIBILITE DU SIMULATEUR (aucune suppression definitive) ===')
    # Scenario purement exploratoire : garder les prix entre P1 et P99 par type.
    lo = sales.groupby('type_local').prix_m2.transform(lambda x:x.quantile(.01))
    hi = sales.groupby('type_local').prix_m2.transform(lambda x:x.quantile(.99))
    trimmed = sales[sales.prix_m2.between(lo,hi)]
    for label, sample in [('Reference',sales),('Scenario P1-P99',trimmed)]:
        print(f'\n{label} : {len(sample):,} ventes')
        for kind,budget,surface in [('Appartement',250000,60),('Maison',100000,80)]:
            for threshold in (5,10,20):
                stats = commune_stats(sample,kind,threshold)
                result = simulate(stats,budget,surface)
                print(f'{kind}, {budget} EUR, {surface} m2, seuil {threshold:2d} : {int(result.accessible.sum())} / {len(result)} zones')
    print('\n=== 4. CONTROLE GEOGRAPHIQUE PAR TYPE (seuil 5) ===')
    codes = {str(f.get('properties',{}).get('code','')) for f in geo['features']}
    for kind in (*TYPES,'Tous'):
        stats = commune_stats(sales,kind,5)
        missing = stats[~stats.code_commune.isin(codes)]
        print(f'{kind} : {len(missing)} / {len(stats)} zones sans contour')
        if not missing.empty:
            print(missing[['code_commune','nom_commune','ventes']].to_string(index=False))
    print('\nAucun fichier source ni regle de nettoyage modifie.')
    print('Le scenario P1-P99 est un test de sensibilite, pas une preuve d erreur des ventes.')


if __name__ == '__main__':
    audit(*load_real())
