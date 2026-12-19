"""Diagnostic des donnees DVF 2024, sans modifier les donnees ni l'application."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # racine du projet
from data_loader import load_real
from analysis import clean_sales, commune_stats, simulate


def audit(raw, geo):
    sales = clean_sales(raw)
    total = raw.id_mutation.nunique()
    print('=== AUDIT DVF 2024 ===')
    print(f'Lignes brutes : {len(raw):,}')
    print(f'Identifiants de mutation distincts (hors NA) : {total:,}')
    print(f'Mutations retenues : {len(sales):,}')
    print(f'Part retenue : {len(sales)/total:.1%}' if total else 'Part retenue : non calculable')
    print(f'Identifiants dupliques apres nettoyage : {sales.id_mutation.duplicated().sum()}')
    print('\n=== DISTRIBUTION DU PRIX AU M2 PAR TYPE ===')
    print(sales.groupby('type_local').prix_m2.agg(ventes='size', minimum='min', p01=lambda x:x.quantile(.01), mediane='median', p99=lambda x:x.quantile(.99), maximum='max').round(2).to_string())
    print('\n=== TOP 10 (5 ventes minimum, tous types) ===')
    print(commune_stats(sales, 'Tous', 5).head(10)[['nom_commune','ventes','prix_m2']].round(2).to_string(index=False))
    stats = commune_stats(sales, 'Appartement', 5)
    codes = {str(f.get('properties',{}).get('code','')) for f in geo['features']}
    print('\n=== CONTROLE GEOGRAPHIQUE (appartements, 5 ventes minimum) ===')
    print(f'Zones avec statistiques : {len(stats)}')
    missing = stats[~stats.code_commune.isin(codes)]
    print(f'Zones sans contour correspondant : {len(missing)}')
    if not missing.empty:
        print(missing[['code_commune','nom_commune','ventes']].to_string(index=False))
    print('\n=== CONTROLE DU SIMULATEUR ===')
    for budget, surface, kind in [(100000,80,'Maison'), (250000,60,'Appartement'), (500000,60,'Appartement')]:
        result = simulate(commune_stats(sales, kind, 5), budget, surface)
        print(f'{kind}, {surface} m2, {budget} EUR : {result.accessible.sum()} / {len(result)} zones dans le budget')
    print('\nLes valeurs extremes sont signalees par les statistiques, pas supprimees.')
    print('Ce diagnostic ne valide pas a lui seul la qualite des donnees.')


if __name__ == '__main__':
    audit(*load_real())
