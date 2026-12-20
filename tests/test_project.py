import numpy as np
import pandas as pd
import pytest
from analysis import clean_sales, commune_stats, simulate
from demo import demo_data
from main import render

@pytest.fixture
def raw():
    return demo_data()[0]

def test_demo_unique(raw):
    s=clean_sales(raw)
    assert len(s)==168 and s.id_mutation.is_unique

def test_multiple_housing_excluded(raw):
    one=raw.iloc[[0]]
    s=clean_sales(pd.concat([raw,one],ignore_index=True))
    assert one.iloc[0].id_mutation not in set(s.id_mutation)

def test_dependency_allowed(raw):
    one=raw.iloc[[0]].copy(); one['type_local']='Dépendance'; one['surface_reelle_bati']=0
    assert len(clean_sales(pd.concat([raw,one],ignore_index=True)))==168

def test_commercial_excluded(raw):
    one=raw.iloc[[0]].copy(); one['type_local']='Local industriel. commercial ou assimilé'
    assert len(clean_sales(pd.concat([raw,one],ignore_index=True)))==167

def test_invalid_values(raw):
    raw.loc[0,'surface_reelle_bati']=0; raw.loc[1,'valeur_fonciere']=None; raw.loc[2,'date_mutation']='2023-01-01'
    assert len(clean_sales(raw))==165

def test_median_and_top(raw):
    stats=commune_stats(clean_sales(raw),'Appartement')
    assert len(stats)==12 and stats.iloc[0].prix_m2==pytest.approx(11000)
    assert stats.ventes.eq(7).all() and stats.prix_m2.is_monotonic_decreasing

def test_threshold(raw):
    assert commune_stats(clean_sales(raw),'Maison',8).empty

def test_simulate_boundary(raw):
    stats=commune_stats(clean_sales(raw),'Appartement')
    result=simulate(stats,2600*60,60)
    assert result.iloc[0].accessible and result.iloc[0].cout_estime==pytest.approx(156000)
    assert result.accessible.sum()==1

@pytest.mark.parametrize('budget,surface',[(0,60),(100,-1),(float('nan'),60)])
def test_bad_inputs(raw,budget,surface):
    with pytest.raises(ValueError): simulate(commune_stats(clean_sales(raw)),budget,surface)

def test_render(raw):
    page=render(clean_sales(raw),demo_data()[1],True)
    assert 'MODE DÉMONSTRATION' in page and 'Zone fictive' in page and 'name="budget"' in page

def test_empty_render(raw):
    assert 'Aucun résultat' in render(clean_sales(raw),demo_data()[1],True,min_sales=100)

def test_real_render_path(raw):
    assert 'MODE DÉMONSTRATION' not in render(clean_sales(raw),demo_data()[1],False)

def test_empty_code_commune_excluded(raw):
    """Un code commune vide ou composé d'espaces doit être exclu."""
    raw.loc[0, 'code_commune'] = ''
    raw.loc[1, 'code_commune'] = '  '
    assert len(clean_sales(raw)) == 166

def test_multiple_valeurs_foncieres_excluded(raw):
    """Mutation avec deux valeurs foncières différentes sur deux lignes."""
    row = raw.iloc[0].copy()
    row2 = row.copy()
    row2['valeur_fonciere'] = row['valeur_fonciere'] * 2
    row2['surface_reelle_bati'] = row['surface_reelle_bati'] + 10
    dup = pd.concat([raw, row.to_frame().T, row2.to_frame().T], ignore_index=True)
    assert row['id_mutation'] not in set(clean_sales(dup).id_mutation)

def test_multiple_communes_excluded(raw):
    """Mutation avec deux codes commune différents."""
    row = raw.iloc[0].copy()
    row2 = row.copy()
    row2['code_commune'] = 'ZZZZ'
    row2['nom_commune'] = 'Autre zone'
    row2['surface_reelle_bati'] = row['surface_reelle_bati'] + 10
    dup = pd.concat([raw, row.to_frame().T, row2.to_frame().T], ignore_index=True)
    assert row['id_mutation'] not in set(clean_sales(dup).id_mutation)

def test_multiple_natures_excluded(raw):
    """Mutation avec deux natures de mutation différentes."""
    row = raw.iloc[0].copy()
    row2 = row.copy()
    row2['nature_mutation'] = 'Vente en l\'état futur d\'achèvement'
    row2['surface_reelle_bati'] = row['surface_reelle_bati'] + 10
    dup = pd.concat([raw, row.to_frame().T, row2.to_frame().T], ignore_index=True)
    assert row['id_mutation'] not in set(clean_sales(dup).id_mutation)

def test_unknown_type_with_housing_excluded(raw):
    """Mutation avec un type de local inconnu associé à un logement."""
    row = raw.iloc[0].copy()
    row2 = row.copy()
    row2['type_local'] = 'Caravane'
    row2['surface_reelle_bati'] = row['surface_reelle_bati'] + 10
    dup = pd.concat([raw, row.to_frame().T, row2.to_frame().T], ignore_index=True)
    assert row['id_mutation'] not in set(clean_sales(dup).id_mutation)

def test_median_resists_extreme_value(raw):
    """La médiane doit résister à une valeur extrême dans un petit jeu."""
    rows = [
        dict(id_mutation='E1', date_mutation='2024-06-01', nature_mutation='Vente',
             valeur_fonciere=200000, code_commune='E01', nom_commune='Test',
             type_local='Appartement', surface_reelle_bati=50),
        dict(id_mutation='E2', date_mutation='2024-06-01', nature_mutation='Vente',
             valeur_fonciere=220000, code_commune='E01', nom_commune='Test',
             type_local='Appartement', surface_reelle_bati=50),
        dict(id_mutation='E3', date_mutation='2024-06-01', nature_mutation='Vente',
             valeur_fonciere=210000, code_commune='E01', nom_commune='Test',
             type_local='Appartement', surface_reelle_bati=50),
        dict(id_mutation='E4', date_mutation='2024-06-01', nature_mutation='Vente',
             valeur_fonciere=205000, code_commune='E01', nom_commune='Test',
             type_local='Appartement', surface_reelle_bati=50),
        dict(id_mutation='E5', date_mutation='2024-06-01', nature_mutation='Vente',
             valeur_fonciere=999999999, code_commune='E01', nom_commune='Test',
             type_local='Appartement', surface_reelle_bati=50),
    ]
    df = pd.DataFrame(rows)
    s = clean_sales(df)
    stats = commune_stats(s, 'Appartement', 1)
    # Médiane de [4000, 4100, 4200, 4200, 19999999.98] = 4200 €/m²
    # Sans l'extrême, la médiane serait 4100. Avec l'extrême, elle reste 4200.
    assert stats.iloc[0].prix_m2 == pytest.approx(4200, rel=1e-3)
    assert stats.iloc[0].ventes == 5

def test_top10_label_mentions_maisons_appartements(raw):
    """Le graphique Top 10 doit indiquer que maisons et appartements sont réunis."""
    page = render(clean_sales(raw), demo_data()[1], True)
    assert 'maisons et appartements réunis' in page

# --- Tests V0.5 : Évolution 2023→2024 ---

def test_evolution_stats_basic():
    """Vérifie le calcul d'évolution sur données fictives."""
    from analysis import evolution_stats
    s23 = pd.DataFrame({
        'id_mutation': ['a', 'b', 'c'],
        'code_commune': ['C01', 'C01', 'C02'],
        'nom_commune': ['Alpha', 'Alpha', 'Beta'],
        'type_local': ['Appartement', 'Appartement', 'Maison'],
        'prix_m2': [3000., 5000., 4000.],
        'date_mutation': ['2023-06-01'] * 3,
    })
    s24 = pd.DataFrame({
        'id_mutation': ['d', 'e', 'f'],
        'code_commune': ['C01', 'C01', 'C02'],
        'nom_commune': ['Alpha', 'Alpha', 'Beta'],
        'type_local': ['Appartement', 'Appartement', 'Maison'],
        'prix_m2': [3300., 5500., 3600.],
        'date_mutation': ['2024-06-01'] * 3,
    })
    evo = evolution_stats(s23, s24, 'Tous', 1)
    assert len(evo) == 2
    # C01 : médiane 3000→4400 ? Non : 3000,5000 -> médiane 4000 ; 3300,5500 -> médiane 4400
    # C02 : 4000→3600
    c01 = evo[evo.code_commune == 'C01'].iloc[0]
    c02 = evo[evo.code_commune == 'C02'].iloc[0]
    assert c01.prix_m2_2023 == pytest.approx(4000)
    assert c01.prix_m2_2024 == pytest.approx(4400)
    assert c01.evolution_pct == pytest.approx(10.0)
    assert c02.evolution_pct == pytest.approx(-10.0)

def test_evolution_stats_missing_commune():
    """Commune présente une année mais pas l'autre doit être exclue."""
    from analysis import evolution_stats
    s23 = pd.DataFrame({
        'id_mutation': ['a', 'b'],
        'code_commune': ['C01', 'C02'],
        'nom_commune': ['Alpha', 'Beta'],
        'type_local': ['Appartement', 'Appartement'],
        'prix_m2': [3000., 4000.],
        'date_mutation': ['2023-06-01'] * 2,
    })
    s24 = pd.DataFrame({
        'id_mutation': ['c'],
        'code_commune': ['C01'],
        'nom_commune': ['Alpha'],
        'type_local': ['Appartement'],
        'prix_m2': [3300.],
        'date_mutation': ['2024-06-01'],
    })
    evo = evolution_stats(s23, s24, 'Tous', 1)
    assert len(evo) == 1
    assert evo.iloc[0].code_commune == 'C01'

def test_evolution_stats_division_by_zero():
    """Prix 2023 à zéro → évolution non calculable (NaN)."""
    from analysis import evolution_stats
    s23 = pd.DataFrame({
        'id_mutation': ['a'],
        'code_commune': ['C01'],
        'nom_commune': ['Alpha'],
        'type_local': ['Appartement'],
        'prix_m2': [0.],
        'date_mutation': ['2023-06-01'],
    })
    s24 = pd.DataFrame({
        'id_mutation': ['b'],
        'code_commune': ['C01'],
        'nom_commune': ['Alpha'],
        'type_local': ['Appartement'],
        'prix_m2': [3000.],
        'date_mutation': ['2024-06-01'],
    })
    evo = evolution_stats(s23, s24, 'Tous', 1)
    assert len(evo) == 1
    assert np.isnan(evo.iloc[0].evolution_pct)

def test_evolution_stats_threshold():
    """Seuil minimum respecté pour les deux années."""
    from analysis import evolution_stats
    s23 = pd.DataFrame({
        'id_mutation': ['a', 'b'],
        'code_commune': ['C01', 'C01'],
        'nom_commune': ['Alpha', 'Alpha'],
        'type_local': ['Appartement', 'Appartement'],
        'prix_m2': [3000., 3100.],
        'date_mutation': ['2023-06-01'] * 2,
    })
    s24 = pd.DataFrame({
        'id_mutation': ['c'],
        'code_commune': ['C01'],
        'nom_commune': ['Alpha'],
        'type_local': ['Appartement'],
        'prix_m2': [3300.],
        'date_mutation': ['2024-06-01'],
    })
    # Seuil à 2 : 2023 a 2 ventes, 2024 n'en a qu'1 → exclu
    evo = evolution_stats(s23, s24, 'Tous', 2)
    assert evo.empty

def test_evolution_demo_render():
    """La section évolution apparaît dans le rendu démo."""
    from demo import demo_data_2023
    raw_2024, geo = demo_data()
    raw_2023 = demo_data_2023()
    sales_2023 = clean_sales(raw_2023, '2023')
    sales_2024 = clean_sales(raw_2024, '2024')
    page = render(sales_2024, geo, True, sales_2023=sales_2023, sales_2024=sales_2024)
    assert 'Évolution du marché immobilier' in page
    assert '2023→2024' in page

def test_evolution_invalid_kind():
    """Type invalide dans evolution_stats doit lever une erreur."""
    from analysis import evolution_stats
    import pandas as pd
    s23 = pd.DataFrame({'id_mutation': ['a'], 'code_commune': ['C01'],
                        'nom_commune': ['A'], 'type_local': ['Appartement'],
                        'prix_m2': [3000.], 'date_mutation': ['2023-01-01']})
    s24 = s23.copy()
    s24['prix_m2'] = [3300.]
    with pytest.raises(ValueError):
        evolution_stats(s23, s24, 'Inconnu')


# --- Tests V0.5.3 : Dédoublonnage des logements répétés ---

def test_duplicate_housing_deduplicated():
    """Un même logement répété (mêmes pièces, même parcelle) n'est gardé qu'une fois."""
    rows = [
        dict(id_mutation='M1', date_mutation='2024-06-01', nature_mutation='Vente',
             valeur_fonciere=200000, code_commune='C01', nom_commune='Alpha',
             type_local='Maison', surface_reelle_bati=80,
             nombre_pieces_principales=4, id_parcelle='P001'),
        dict(id_mutation='M1', date_mutation='2024-06-01', nature_mutation='Vente',
             valeur_fonciere=200000, code_commune='C01', nom_commune='Alpha',
             type_local='Maison', surface_reelle_bati=80,
             nombre_pieces_principales=4, id_parcelle='P001'),
    ]
    s = clean_sales(pd.DataFrame(rows))
    assert 'M1' in set(s.id_mutation)
    assert len(s[s.id_mutation == 'M1']) == 1


def test_different_pieces_keeps_excluded():
    """Deux lignes avec un nombre de pièces différent restent exclues (vrais logements distincts)."""
    rows = [
        dict(id_mutation='M2', date_mutation='2024-06-01', nature_mutation='Vente',
             valeur_fonciere=250000, code_commune='C01', nom_commune='Alpha',
             type_local='Appartement', surface_reelle_bati=50,
             nombre_pieces_principales=2, id_parcelle='P002'),
        dict(id_mutation='M2', date_mutation='2024-06-01', nature_mutation='Vente',
             valeur_fonciere=250000, code_commune='C01', nom_commune='Alpha',
             type_local='Appartement', surface_reelle_bati=50,
             nombre_pieces_principales=3, id_parcelle='P002'),
    ]
    s = clean_sales(pd.DataFrame(rows))
    assert 'M2' not in set(s.id_mutation)


def test_different_parcelle_keeps_excluded():
    """Deux lignes avec une parcelle différente restent exclues (lots distincts)."""
    rows = [
        dict(id_mutation='M3', date_mutation='2024-06-01', nature_mutation='Vente',
             valeur_fonciere=300000, code_commune='C01', nom_commune='Alpha',
             type_local='Maison', surface_reelle_bati=100,
             nombre_pieces_principales=5, id_parcelle='P003'),
        dict(id_mutation='M3', date_mutation='2024-06-01', nature_mutation='Vente',
             valeur_fonciere=300000, code_commune='C01', nom_commune='Alpha',
             type_local='Maison', surface_reelle_bati=100,
             nombre_pieces_principales=5, id_parcelle='P004'),
    ]
    s = clean_sales(pd.DataFrame(rows))
    assert 'M3' not in set(s.id_mutation)
