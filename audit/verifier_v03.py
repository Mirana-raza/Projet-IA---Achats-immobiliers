"""Controle reel avant/apres harmonisation; ne modifie aucun fichier source."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # racine du projet
from analysis import clean_sales, harmonize_geography, commune_stats, simulate
from data_loader import load_real

raw, geo = load_real()
original = clean_sales(raw)
merged = harmonize_geography(original, geo)
codes = {str(f.get('properties', {}).get('code', '')) for f in geo['features']}
print('=== V0.3 : CONTROLE GEOGRAPHIQUE ===')
print('Ventes avant / apres :', len(original), '/', len(merged))
print('Mutations de Pierrefitte avant :', int(original.code_commune.eq('93059').sum()))
print('Mutations de Pierrefitte apres :', int(merged.code_commune.eq('93059').sum()))
assert original.id_mutation.equals(merged.id_mutation) and original.prix_m2.equals(merged.prix_m2), 'Ventes ou prix modifies !'
print('Identifiants et prix inchanges : OK')
for kind in ('Appartement','Maison','Tous'):
    before = commune_stats(original, kind, 5)
    after = commune_stats(merged, kind, 5)
    missing = after[~after.code_commune.isin(codes)]
    print(f'{kind} : {len(before)} -> {len(after)} zones ; {len(missing)} sans contour apres correction')
    if not missing.empty:
        print(missing[['code_commune','nom_commune','ventes']].to_string(index=False))
    print(after.loc[after.code_commune.eq('93066'), ['nom_commune','ventes','prix_m2']].to_string(index=False))
for kind, budget, surface in [('Appartement',250000,60),('Maison',100000,80)]:
    result = simulate(commune_stats(merged,kind,5),budget,surface)
    print(f'{kind}, {budget} EUR, {surface} m2 : {int(result.accessible.sum())}/{len(result)} zones dans le budget')
print('Fin du controle; sources originales conservees.')
