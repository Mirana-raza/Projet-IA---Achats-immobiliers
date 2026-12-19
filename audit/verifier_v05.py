"""V0.5 : Contrôle de l'évolution 2023→2024 sur données réelles."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # racine du projet

from data_loader import load_both_years
from analysis import clean_sales, harmonize_geography, evolution_stats

print("=== V0.5 : CONTRÔLE ÉVOLUTION 2023 -> 2024 ===")

# Chargement des deux années
try:
    raw_2023, raw_2024, geo = load_both_years()
except Exception as e:
    print(f"ERREUR chargement : {e}")
    sys.exit(1)

print(f"Lignes brutes 2023 : {len(raw_2023)}")
print(f"Lignes brutes 2024 : {len(raw_2024)}")

# Nettoyage
sales_2023 = clean_sales(raw_2023, '2023')
sales_2024 = clean_sales(raw_2024, '2024')

# Harmonisation géographique (même référentiel pour les deux années)
sales_2023 = harmonize_geography(sales_2023, geo)
sales_2024 = harmonize_geography(sales_2024, geo)

print(f"Ventes nettes 2023 : {len(sales_2023)}")
print(f"Ventes nettes 2024 : {len(sales_2024)}")

# Évolution par type
for kind in ('Appartement', 'Maison', 'Tous'):
    evo = evolution_stats(sales_2023, sales_2024, kind, min_sales=5)
    print(f"\n--- {kind} : {len(evo)} communes comparables ---")
    if not evo.empty:
        print(evo[['nom_commune', 'ventes_2023', 'ventes_2024',
                    'prix_m2_2023', 'prix_m2_2024', 'evolution_pct']].to_string(index=False))

# Vérifications
print("\n--- VÉRIFICATIONS ---")
evo_all = evolution_stats(sales_2023, sales_2024, 'Tous', min_sales=5)
assert not evo_all.empty, "Aucune commune comparable trouvée !"
assert 'evolution_pct' in evo_all.columns
assert evo_all['evolution_pct'].notna().any(), "Toutes les évolutions sont NaN"
print(f"Communes comparables (Tous, min_sales=5) : {len(evo_all)}")
print(f"Évolution médiane : {evo_all['evolution_pct'].median():.1f} %")
print("Contrôle V0.5 terminé avec succès.")