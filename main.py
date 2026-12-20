"""ImmoBudget Île-de-France : application web locale, sans serveur externe."""
import argparse
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from pathlib import Path
import html
import webbrowser
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs
from analysis import clean_sales, commune_stats, simulate, harmonize_geography, evolution_stats
from data_loader import load_real, load_both_years
from demo import demo_data, demo_data_2023
from geography import departement_overlay, geo_bounds, lighten_geojson, DEPARTEMENTS, PETITE_COURONNE

VERSION = 'V0.5.2'

# Palette : lisible par les daltoniens (bleu-vert / ambre), mêmes teintes partout.
INK = '#1b2830'
MUTED = '#5b6870'
BRAND = '#0f5560'
DANS_BUDGET = '#0e8291'
HORS_BUDGET = '#ec9f2e'
SANS_DONNEES = '#d3d8db'
BAISSE = '#0e8291'
HAUSSE = '#d0581c'
LABEL_HALO = '0 0 3px #fff, 0 0 3px #fff, 0 0 4px #fff, 0 0 6px #fff'
FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'

# Une zone est jugée fragile si elle compte moins de ventes que ce seuil pour une des deux années.
SEUIL_FRAGILE = 10

STYLE = '''
:root {
  --paper: #f3f5f3; --ink: #1b2830; --muted: #5b6870; --rule: #d9deda;
  --brand: #0f5560; --in: #0e8291; --out: #ec9f2e; --none: #d3d8db; --up: #d0581c;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
@media (prefers-reduced-motion: reduce) { html { scroll-behavior: auto; } }
body { margin: 0; background: var(--paper); color: var(--ink);
  font: 16px/1.55 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  font-variant-numeric: tabular-nums; }
.wrap { max-width: 1240px; margin: 0 auto; padding: 0 28px; }
main { padding-bottom: 48px; }
a { color: var(--in); }
:focus-visible { outline: 3px solid var(--out); outline-offset: 2px; }

/* Bandeau de titre */
.band { background: var(--brand); color: white;
  background-image: linear-gradient(100deg, #0f5560 0%, #0e6b76 100%); }
.band .wrap { padding-top: 26px; padding-bottom: 22px; }
.band h1 { margin: 0; font-size: 30px; font-weight: 700; letter-spacing: -.015em; }
.band p { margin: 4px 0 0; color: #cfe7ea; font-size: 17px; }

/* Menu fixé en haut pendant le défilement */
.menu { position: sticky; top: 0; z-index: 10; background: white;
  border-bottom: 1px solid var(--rule); box-shadow: 0 2px 10px rgba(27,40,48,.06); }
.menu .wrap { display: flex; gap: 4px 6px; overflow-x: auto; white-space: nowrap; }
.menu a { display: inline-block; padding: 12px 12px; color: var(--ink); text-decoration: none;
  font-size: 15px; font-weight: 600; border-bottom: 3px solid transparent; }
.menu a:hover { border-bottom-color: var(--in); color: var(--brand); }
section, .answer { scroll-margin-top: 60px; }

/* Bloc réponse : formulaire + carte */
.answer { display: grid; grid-template-columns: 320px 1fr; gap: 32px; padding: 26px 0 8px; }
form { display: grid; gap: 14px; align-content: start; }
label { display: grid; gap: 4px; font-size: 14px; font-weight: 600; }
input, select { padding: 9px 10px; border: 1px solid #b9c2c6; border-radius: 5px;
  font: inherit; background: white; color: var(--ink); width: 100%; }
button { padding: 12px 16px; border: 0; border-radius: 5px; background: var(--out);
  color: var(--ink); font: inherit; font-weight: 700; cursor: pointer; }
button:hover { background: #f3b04f; }
details { font-size: 14px; }
summary { cursor: pointer; color: var(--muted); font-weight: 600; }
details label { margin-top: 10px; }
details p { margin: 6px 0 0; color: var(--muted); font-weight: 400; }
.facts { margin: 18px 0 0; padding: 14px 16px; background: white; border-radius: 8px;
  border-left: 4px solid var(--in); font-size: 14px; color: var(--muted); }
.facts p { margin: 0 0 4px; } .facts b { color: var(--ink); }
.verdict { margin: 0 0 4px; font-size: 30px; line-height: 1.2; font-weight: 700; letter-spacing: -.015em; }
.verdict strong { color: var(--in); }
.verdict-sub { margin: 0 0 12px; color: var(--muted); }
.legend { display: flex; flex-wrap: wrap; gap: 6px 20px; font-size: 14px; margin: 10px 0 4px; }
.legend i { display: inline-block; width: 14px; height: 14px; border-radius: 3px;
  margin-right: 6px; vertical-align: -2px; }
.legend .line { width: 18px; height: 0; border-top: 3px solid var(--ink); border-radius: 0; vertical-align: 4px; }
.hint { font-size: 13px; color: var(--muted); margin: 4px 0 0; }

/* Cadres autour des cartes, graphiques et tableaux */
.frame { background: white; border: 1px solid #dde3e0; border-radius: 10px; padding: 14px 16px;
  box-shadow: 0 1px 2px rgba(27,40,48,.05), 0 6px 18px rgba(27,40,48,.05); }

/* Sections */
section.block { padding: 34px 0 6px; }
h2 { font-size: 22px; margin: 0 0 4px; letter-spacing: -.01em; padding-left: 12px;
  border-left: 5px solid var(--in); }
h3 { font-size: 16px; margin: 0 0 4px; }
.lead { color: var(--muted); margin: 6px 0 14px; max-width: 72ch; }
.note { border-left: 4px solid var(--out); padding: 10px 14px; margin: 12px 0 16px;
  background: #fff7ea; border-radius: 0 6px 6px 0; max-width: 82ch; }
.warn { background: #fdecc8; border-left: 5px solid var(--out); padding: 12px 16px;
  margin: 18px 0 0; font-weight: 600; border-radius: 0 6px 6px 0; }
.figures { display: flex; flex-wrap: wrap; gap: 12px; margin: 12px 0 6px; }
.figures div { font-size: 14px; color: var(--muted); background: white; border-radius: 8px;
  padding: 10px 16px; border-top: 3px solid var(--rule); min-width: 140px; }
.figures b { display: block; font-size: 24px; color: var(--ink); font-weight: 700; }
.figures .down { color: var(--in); } .figures .up { color: var(--up); }
.figures div:has(.down) { border-top-color: var(--in); }
.figures div:has(.up) { border-top-color: var(--up); }
.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 22px; margin-top: 8px; }

/* Tableaux triables */
.tools { display: flex; flex-wrap: wrap; gap: 10px 20px; align-items: end; margin: 4px 0 10px; }
.tools label { max-width: 280px; font-weight: 600; }
.tools span { font-size: 13px; color: var(--muted); }
/* Tableau bloqué par défaut (environ 15 lignes visibles) : la molette fait défiler la page.
   Un clic le rend défilable ; il se bloque à nouveau quand la souris en sort. */
.scroll { max-height: 652px; overflow: hidden; padding: 0; cursor: pointer; }
.scroll.actif { overflow: auto; overscroll-behavior: contain; cursor: auto;
  outline: 2px solid var(--in); outline-offset: -2px; }
table { width: 100%; border-collapse: collapse; font-size: 14px; }
th, td { padding: 9px 12px; border-bottom: 1px solid #edf0ee; text-align: left; white-space: nowrap; }
tbody tr:nth-child(even) { background: #f9faf9; }
tbody tr:hover { background: #e9f4f5; }
th { position: sticky; top: 0; background: #e5eeef; z-index: 1; }
th button { all: unset; cursor: pointer; font-weight: 700; }
th button:focus-visible { outline: 3px solid var(--out); }
th button::after { content: " \\2195"; color: #8b989e; font-weight: 400; }
th[aria-sort="ascending"] button::after { content: " \\2191"; color: var(--brand); }
th[aria-sort="descending"] button::after { content: " \\2193"; color: var(--brand); }
td.num, th.num { text-align: right; }
.ok { color: var(--in); font-weight: 700; }
.ko { color: #a35d00; font-weight: 700; }
.up { color: var(--up); font-weight: 700; } .down { color: var(--in); font-weight: 700; }
.tag { display: inline-block; margin-left: 6px; padding: 0 6px; border-radius: 3px;
  background: #fbe5c2; color: #7a4a10; font-size: 12px; }
footer { margin-top: 36px; padding: 16px 0 0; border-top: 1px solid var(--rule);
  font-size: 13px; color: var(--muted); }

@media (max-width: 860px) {
  .wrap { padding: 0 16px; }
  .answer, .two-col { grid-template-columns: 1fr; gap: 20px; }
  .verdict { font-size: 24px; }
  .band h1 { font-size: 24px; }
}
'''

# Tri au clic sur les en-têtes et filtre par nom ; sans dépendance externe.
SCRIPT = '''
document.querySelectorAll('table.sortable').forEach(function (table) {
  var heads = table.querySelectorAll('th');
  heads.forEach(function (th, col) {
    var btn = th.querySelector('button');
    if (!btn) return;
    btn.addEventListener('click', function () {
      var asc = th.getAttribute('aria-sort') !== 'ascending';
      heads.forEach(function (h) { h.removeAttribute('aria-sort'); });
      th.setAttribute('aria-sort', asc ? 'ascending' : 'descending');
      var numeric = th.dataset.type === 'num';
      var body = table.tBodies[0];
      var rows = Array.prototype.slice.call(body.rows);
      rows.sort(function (a, b) {
        var x = a.cells[col].dataset.v, y = b.cells[col].dataset.v;
        var r = numeric ? parseFloat(x) - parseFloat(y) : x.localeCompare(y, 'fr');
        return asc ? r : -r;
      });
      rows.forEach(function (r) { body.appendChild(r); });
    });
  });
});
// Sur petit écran, la carte est limitée par la largeur : on réduit sa hauteur pour éviter le vide.
if (window.matchMedia('(max-width: 860px)').matches && window.Plotly) {
  document.querySelectorAll('.map-frame .plotly-graph-div').forEach(function (div) {
    div.style.height = '380px';
    if (div.parentElement) div.parentElement.style.height = '380px';
    window.Plotly.relayout(div, {height: 380});
  });
}
// Tableaux : un clic les rend défilables, la sortie de la souris les bloque à nouveau.
document.querySelectorAll('.scroll').forEach(function (box) {
  box.addEventListener('click', function () { box.classList.add('actif'); });
  box.addEventListener('mouseleave', function () { box.classList.remove('actif'); });
});
document.querySelectorAll('input[data-filter]').forEach(function (input) {
  var table = document.getElementById(input.dataset.filter);
  var count = document.getElementById(input.dataset.filter + '-count');
  input.addEventListener('input', function () {
    var q = input.value.trim().toLocaleLowerCase('fr').normalize('NFD').replace(/[\\u0300-\\u036f]/g, '');
    var shown = 0;
    Array.prototype.forEach.call(table.tBodies[0].rows, function (row) {
      var name = row.cells[0].dataset.v.toLocaleLowerCase('fr').normalize('NFD').replace(/[\\u0300-\\u036f]/g, '');
      var ok = name.indexOf(q) !== -1;
      row.hidden = !ok; if (ok) shown++;
    });
    if (count) count.textContent = shown + ' zone(s) affichée(s)';
  });
});
'''


def fmt(n):
    """Nombre entier au format français (espace fine insécable pour les milliers)."""
    return f'{n:,.0f}'.replace(',', '\u202f')


def fmt_pct(v):
    """Pourcentage signé au format français : +4,3 %."""
    return f'{v:+.1f}\u00a0%'.replace('.', ',')


def surface_possible(prix_m2, budget):
    """Surface achetable avec le budget, au prix médian de la zone (arrondie au m² inférieur)."""
    return int(budget // prix_m2) if prix_m2 > 0 else 0


def budget_phrase(r, budget):
    """Phrase concrète pour un acheteur : surface possible, ou montant manquant (arrondi à 1 000 €)."""
    if r.accessible:
        return f'Dans votre budget : environ {fmt(surface_possible(r.prix_m2, budget))} m² ici'
    manque = max(1000, round((r.cout_estime - budget) / 1000) * 1000)
    return f'Hors budget : il manque environ {fmt(manque)} €'


def chart_html(fig, zoom=False, toolbar=True):
    config = {'displaylogo': False, 'responsive': True, 'scrollZoom': zoom,
              'modeBarButtonsToRemove': ['select2d', 'lasso2d'],
              'locale': 'fr'}
    if not toolbar:
        config['displayModeBar'] = False
    return fig.to_html(full_html=False, include_plotlyjs=False, config=config)


def style_figure(fig, height):
    """Typographie et formats français communs à tous les graphiques."""
    fig.update_layout(height=height, font=dict(family=FONT, color=INK, size=13),
                      separators=', ', paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                      hoverlabel=dict(font=dict(family=FONT)))
    return fig


def th(label, kind='text', sort=None):
    """En-tête de colonne triable ; kind='num' aligne à droite et trie numériquement."""
    cls = ' class="num"' if kind == 'num' else ''
    aria = f' aria-sort="{sort}"' if sort else ''
    return f'<th{cls} data-type="{kind}"{aria}><button type="button">{label}</button></th>'


def td(text, value, kind='text', cls=''):
    classes = ' '.join(c for c in (cls, 'num' if kind == 'num' else '') if c)
    attr = f' class="{classes}"' if classes else ''
    return f'<td{attr} data-v="{html.escape(str(value))}">{text}</td>'


def add_landmarks(fig, geo):
    """Contours des départements en trait épais et leurs noms, pour se repérer sur la carte."""
    try:
        overlay = departement_overlay(geo)
    except Exception:
        return False
    if not overlay['labels']:
        return False
    fig.add_trace(go.Scattergeo(lon=overlay['lon'], lat=overlay['lat'], mode='lines',
                                line=dict(color=INK, width=2.2), hoverinfo='skip', showlegend=False))
    labels = overlay['labels']
    font = dict(family=FONT, color=INK, size=[13 if lab[0] in PETITE_COURONNE else 14 for lab in labels])
    common = dict(lon=[lab[2] for lab in labels], lat=[lab[3] for lab in labels], mode='text',
                  text=[f'<b>{lab[1]}</b>' for lab in labels],
                  hovertext=[f'{DEPARTEMENTS[lab[0]]} ({lab[0]})' for lab in labels],
                  hoverinfo='text', showlegend=False)
    try:
        # Halo blanc autour des noms (Plotly récent) ; sans lui sur les versions plus anciennes.
        trace = go.Scattergeo(textfont=dict(font, shadow=LABEL_HALO), **common)
    except ValueError:
        trace = go.Scattergeo(textfont=font, **common)
    fig.add_trace(trace)
    return True


def landmarks_legend(geo):
    """Légende des repères, uniquement si des départements réels figurent dans les contours."""
    codes = {str(f.get('properties', {}).get('code', ''))[:2] for f in geo.get('features', [])}
    if not codes & set(DEPARTEMENTS):
        return ''
    return ('<span><i class="line"></i>Limite de département '
            '(92 Hauts-de-Seine, 93 Seine-Saint-Denis, 94 Val-de-Marne)</span>')


def geo_map(geo, locations, values, tips, colorscale, zmin, zmax, grey_codes=(), grey_tips=()):
    """Carte choroplèthe en une seule couche : les zones non classées reçoivent une valeur
    réservée, affichée en gris (les contours ne sont ainsi intégrés qu'une fois dans la page)."""
    grey_codes, grey_tips = list(grey_codes), list(grey_tips)
    if grey_codes:
        b = 0.1 / 1.1                       # part de l'échelle réservée au gris
        span = zmax - zmin
        grey_value = zmin - span * 0.1
        scale = [[0, SANS_DONNEES], [b - 1e-6, SANS_DONNEES]] + [[b + p * (1 - b), c] for p, c in colorscale]
        z = [grey_value] * len(grey_codes) + list(values)
        z_min = grey_value
    else:
        scale, z, z_min = colorscale, list(values), zmin
    fig = go.Figure(go.Choropleth(
        geojson=geo, locations=grey_codes + list(locations), featureidkey='properties.code',
        z=z, zmin=z_min, zmax=zmax, colorscale=scale, showscale=False,
        text=grey_tips + list(tips), hovertemplate='%{text}<extra></extra>',
        marker_line_color='#ffffff', marker_line_width=.4))
    add_landmarks(fig, geo)
    fig.update_geos(visible=False, projection_type='mercator', bgcolor='rgba(0,0,0,0)')
    bounds = geo_bounds(geo)
    if bounds:
        lon_min, lat_min, lon_max, lat_max = bounds
        mx = (lon_max - lon_min) * 0.03
        my = (lat_max - lat_min) * 0.03
        fig.update_geos(lonaxis_range=[lon_min - mx, lon_max + mx],
                        lataxis_range=[lat_min - my, lat_max + my],
                        center=dict(lon=(lon_min + lon_max) / 2, lat=(lat_min + lat_max) / 2))
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), dragmode='pan')
    return style_figure(fig, 600)


def render_evolution(sales_2023, sales_2024, geo, kind='Tous', min_sales=5):
    """Section « évolution 2023→2024 »."""
    h23 = harmonize_geography(sales_2023, geo)
    h24 = harmonize_geography(sales_2024, geo)
    evo = evolution_stats(h23, h24, kind, min_sales)
    head = '<section class="block" id="evolution"><h2>Évolution du marché immobilier 2023→2024</h2>'
    if evo.empty:
        return head + '<p class="lead">Pas assez de ventes pour comparer les deux années avec ces critères. Essayez un seuil de ventes plus bas.</p></section>'

    nb_zones = len(evo)
    median_evo = evo.evolution_pct.median()
    nb_hausses = int((evo.evolution_pct > 0).sum())
    nb_baisses = int((evo.evolution_pct < 0).sum())
    fragile = (evo.ventes_2023 < SEUIL_FRAGILE) | (evo.ventes_2024 < SEUIL_FRAGILE)
    nb_fragiles = int(fragile.sum())

    # Graphique : seulement les zones solides, car les écarts extrêmes viennent surtout des petits effectifs.
    robust = evo[~fragile]
    chart_src = robust if len(robust) else evo
    chart_scope = (f'zones d’au moins {SEUIL_FRAGILE} ventes chaque année' if len(robust)
                   else 'toutes les zones comparables, faute de zones plus solides')
    ordered = chart_src.sort_values('evolution_pct', ascending=False)
    chart_data = (pd.concat([ordered.head(10), ordered.tail(10)], ignore_index=True)
                  .drop_duplicates(subset='code_commune')
                  .sort_values('evolution_pct', ascending=True)   # Plotly place la 1re ligne en bas
                  .reset_index(drop=True))
    bar = go.Figure(go.Bar(
        x=chart_data.evolution_pct, y=chart_data.nom_commune, orientation='h',
        marker_color=[BAISSE if v < 0 else HAUSSE for v in chart_data.evolution_pct],
        text=[fmt_pct(v) for v in chart_data.evolution_pct], textposition='outside', cliponaxis=False,
        customdata=np.stack([chart_data.prix_m2_2023, chart_data.prix_m2_2024,
                             chart_data.ventes_2023, chart_data.ventes_2024], axis=-1),
        hovertemplate=('<b>%{y}</b><br>2023 : %{customdata[0]:,.0f} €/m² (%{customdata[2]} ventes)'
                       '<br>2024 : %{customdata[1]:,.0f} €/m² (%{customdata[3]} ventes)'
                       '<br>Évolution : %{x:+.1f} %<extra></extra>')))
    max_abs = float(chart_data.evolution_pct.abs().max()) * 1.55 or 1
    bar.update_xaxes(range=[-max_abs, max_abs], ticksuffix=' %', zeroline=True,
                     zerolinecolor=INK, zerolinewidth=1, gridcolor='#e4e8e6')
    bar.update_yaxes(automargin=True, ticksuffix='  ')
    bar.update_layout(margin=dict(l=4, r=60, t=8, b=30), showlegend=False, bargap=.35)
    style_figure(bar, max(320, 26 * len(chart_data) + 60))

    # Carte : dégradé saturé à ±20 % ; zones non comparables en gris.
    by_code = evo.set_index('code_commune')
    locations, values, tips, grey, grey_tips = [], [], [], [], []
    for feature in geo['features']:
        props = feature.get('properties', {})
        code = str(props.get('code', ''))
        if not code:
            continue
        if code in by_code.index:
            r = by_code.loc[code]
            pct = r.evolution_pct
            locations.append(code)
            values.append(max(-1, min(1, pct / 20)) if np.isfinite(pct) else 0)
            note = '<br><i>Peu de ventes : à interpréter avec prudence</i>' if (
                r.ventes_2023 < SEUIL_FRAGILE or r.ventes_2024 < SEUIL_FRAGILE) else ''
            tips.append(f'<b>{html.escape(str(r.nom_commune))}</b><br>'
                        f'2023 : {fmt(r.prix_m2_2023)} €/m² ({r.ventes_2023} ventes)<br>'
                        f'2024 : {fmt(r.prix_m2_2024)} €/m² ({r.ventes_2024} ventes)<br>'
                        + (f'Évolution : {fmt_pct(pct)}' if np.isfinite(pct) else 'Évolution non calculable')
                        + note)
        else:
            grey.append(code)
            grey_tips.append(f'<b>{html.escape(str(props.get("nom", code)))}</b><br>'
                             f'Pas assez de ventes pour comparer (moins de {min_sales} une des deux années)')
    mapfig = geo_map(geo, locations, values, tips,
                     [[0, BAISSE], [.45, '#cfe3e5'], [.5, '#f4f5f2'], [.55, '#f2d9c4'], [1, HAUSSE]],
                     -1, 1, grey, grey_tips)
    legend = ('<div class="legend">'
              f'<span><i style="background:{BAISSE}"></i>Baisse</span>'
              '<span><i style="background:#f4f5f2;border:1px solid #c9cfcc"></i>Stable</span>'
              f'<span><i style="background:{HAUSSE}"></i>Hausse</span>'
              f'<span><i style="background:{SANS_DONNEES}"></i>Pas assez de ventes pour comparer</span>'
              f'{landmarks_legend(geo)}</div><p class="hint">Couleur la plus intense à partir de ±20 %. Boutons <b>+</b> et <b>−</b> pour zoomer, faites glisser la carte pour vous déplacer, icône maison pour revenir à la vue d\'ensemble.</p>')

    rows = ''.join(
        '<tr>'
        + td(html.escape(str(r.nom_commune))
             + (' <span class="tag">peu de ventes</span>' if f else ''), r.nom_commune)
        + td(f'{fmt(r.prix_m2_2023)} €', r.prix_m2_2023, 'num')
        + td(f'{fmt(r.prix_m2_2024)} €', r.prix_m2_2024, 'num')
        + td(fmt_pct(r.evolution_pct) if np.isfinite(r.evolution_pct) else '–',
             r.evolution_pct if np.isfinite(r.evolution_pct) else 0, 'num',
             'up' if r.evolution_pct > 0 else 'down')
        + td(str(r.ventes_2023), r.ventes_2023, 'num')
        + td(str(r.ventes_2024), r.ventes_2024, 'num')
        + '</tr>'
        for r, f in zip(evo.sort_values('evolution_pct', ascending=False).itertuples(),
                        fragile.loc[evo.sort_values('evolution_pct', ascending=False).index]))

    fragile_note = ''
    if nb_fragiles:
        fragile_note = (f'<p class="note">{nb_fragiles} zone(s) comptent moins de {SEUIL_FRAGILE} ventes '
                        'pour une des deux années. Avec si peu de ventes, une seule transaction atypique '
                        'peut déplacer la médiane de plusieurs dizaines de pourcents : leur évolution '
                        'est surtout du bruit statistique. Elles restent dans le tableau, marquées '
                        '« peu de ventes », mais sont exclues du graphique.</p>')

    direction = 'baissé' if median_evo < 0 else 'augmenté'
    return f'''{head}
<p class="lead">Prix médians au m², maisons et appartements réunis. Seules les zones comptant au moins {min_sales} ventes chaque année sont comparées.</p>
<div class="figures">
<div><b>{nb_zones}</b>zones comparables</div>
<div><b class="{"down" if median_evo < 0 else "up"}">{fmt_pct(median_evo)}</b>évolution médiane</div>
<div><b class="down">{nb_baisses}</b>zones en baisse</div>
<div><b class="up">{nb_hausses}</b>zones en hausse</div>
<div><b>{fmt(len(h23))} / {fmt(len(h24))}</b>ventes 2023 / 2024</div>
</div>
<p class="lead">Dans la zone médiane, le prix au m² a {direction} de {fmt_pct(abs(median_evo)).lstrip("+")} entre 2023 et 2024. Ce n’est pas un indice à qualité constante : les logements vendus diffèrent d’une année à l’autre.</p>
{fragile_note}
<div class="two-col">
<div class="frame"><h3>Évolution par zone</h3><p class="hint">Les 10 plus fortes hausses et baisses, parmi les {chart_scope}.</p>{chart_html(bar, toolbar=False)}</div>
<div class="frame map-frame"><h3>Carte des évolutions</h3>{chart_html(mapfig)}{legend}
<p class="hint">{len(locations)} zones comparables cartographiées, {len(grey)} zones en gris.</p></div>
</div>
<h3 style="margin-top:26px">Toutes les zones comparables</h3>
<div class="tools"><label>Rechercher une commune<input type="search" data-filter="evo-table" placeholder="Ex. Montreuil"></label>
<span id="evo-table-count">{nb_zones} zone(s) affichée(s)</span><span>Cliquez sur un en-tête pour trier, et cliquez dans le tableau pour faire défiler toutes les lignes.</span></div>
<div class="scroll frame"><table id="evo-table" class="sortable"><thead><tr>
{th("Commune")}{th("Prix médian 2023 (€/m²)", "num")}{th("Prix médian 2024 (€/m²)", "num")}{th("Évolution", "num", "descending")}{th("Ventes 2023", "num")}{th("Ventes 2024", "num")}
</tr></thead><tbody>{rows}</tbody></table></div>
</section>'''


def render(sales, geo, demo=False, budget=250000, surface=60, kind='Appartement', min_sales=5,
           error='', standalone=False, sales_2023=None, sales_2024=None):
    if not demo:
        sales = harmonize_geography(sales, geo)
    stats = commune_stats(sales, kind, min_sales)
    result = simulate(stats, budget, surface)
    accessible = result[result.accessible]

    # Top 10 des zones les plus chères (tous types).
    top = commune_stats(sales, 'Tous', min_sales).head(10).sort_values('prix_m2')
    bar = go.Figure(go.Bar(
        x=top.prix_m2, y=top.nom_commune, orientation='h',
        marker=dict(color=top.prix_m2, colorscale=[[0, '#7cc4cc'], [1, BRAND]]),
        text=[f'{fmt(v)} €' for v in top.prix_m2], textposition='outside', cliponaxis=False,
        customdata=top.ventes,
        hovertemplate='<b>%{y}</b><br>%{x:,.0f} €/m²<br>%{customdata} ventes<extra></extra>'))
    bar.update_xaxes(range=[0, float(top.prix_m2.max()) * 1.2] if len(top) else None,
                     title_text='Prix médian au m²', tickformat=',.0f', ticksuffix=' €', gridcolor='#e4e8e6')
    bar.update_yaxes(automargin=True, ticksuffix='  ')
    bar.update_layout(margin=dict(l=4, r=60, t=8, b=40), showlegend=False, bargap=.35)
    style_figure(bar, 400)

    # Carte d'accessibilité.
    codes = {str(f.get('properties', {}).get('code', '')) for f in geo['features']}
    mapped = result[result.code_commune.isin(codes)].copy()
    by_code = mapped.set_index('code_commune')
    locations, values, tips, grey, grey_tips = [], [], [], [], []
    for feature in geo['features']:
        props = feature.get('properties', {})
        code = str(props.get('code', ''))
        if not code:
            continue
        if code in by_code.index:
            r = by_code.loc[code]
            locations.append(code)
            values.append(1 if r.accessible else 0)
            tips.append(f'<b>{html.escape(str(r.nom_commune))}</b><br>{budget_phrase(r, budget)}<br>'
                        f'Prix médian : {fmt(r.prix_m2)} €/m²<br>Coût estimé pour {fmt(surface)} m² : '
                        f'{fmt(r.cout_estime)} €<br>{r.ventes} ventes en 2024')
        else:
            grey.append(code)
            grey_tips.append(f'<b>{html.escape(str(props.get("nom", code)))}</b><br>'
                             f'Moins de {min_sales} ventes de ce type en 2024 : non classée')
    mapfig = geo_map(geo, locations, values, tips,
                     [[0, HORS_BUDGET], [.5, HORS_BUDGET], [.5, DANS_BUDGET], [1, DANS_BUDGET]],
                     0, 1, grey, grey_tips)
    legend = ('<div class="legend">'
              f'<span><i style="background:{DANS_BUDGET}"></i>Dans votre budget</span>'
              f'<span><i style="background:{HORS_BUDGET}"></i>Hors budget</span>'
              f'<span><i style="background:{SANS_DONNEES}"></i>Moins de {min_sales} ventes : non classée</span>'
              f'{landmarks_legend(geo)}</div><p class="hint">Boutons <b>+</b> et <b>−</b> pour zoomer, faites glisser la carte pour vous déplacer, icône maison pour revenir à la vue d\'ensemble.</p>')
    map_html = chart_html(mapfig)

    if demo:
        # Polygones schématiques sans fond de carte externe, pour un aperçu hors ligne.
        mapfig = go.Figure()
        shown = set()
        for f in geo['features']:
            code = f['properties']['code']
            if code not in by_code.index:
                continue
            r = by_code.loc[code]
            status = 'Dans votre budget' if r.accessible else 'Hors budget'
            coords = f['geometry']['coordinates'][0]
            mapfig.add_trace(go.Scatter(
                x=[c[0] for c in coords], y=[c[1] for c in coords], fill='toself', mode='lines',
                line=dict(color='white', width=2), fillcolor=DANS_BUDGET if r.accessible else HORS_BUDGET,
                name=status, legendgroup=status, showlegend=status not in shown, hoveron='fills',
                text=f'{r.nom_commune} : {fmt(r.prix_m2)} €/m², coût estimé {fmt(r.cout_estime)} €',
                hoverinfo='text'))
            shown.add(status)
        mapfig.update_xaxes(visible=False)
        mapfig.update_yaxes(visible=False, scaleanchor='x', scaleratio=1)
        mapfig.update_layout(margin=dict(l=0, r=0, t=0, b=0), legend=dict(orientation='h', y=-.04))
        style_figure(mapfig, 460)
        map_html = chart_html(mapfig)
        legend = ''

    # Tableau de toutes les zones, trié par coût estimé croissant ; triable en JavaScript.
    rows = ''.join(
        '<tr>'
        + td(html.escape(str(r.nom_commune)), r.nom_commune)
        + td(f'{fmt(r.prix_m2)} €', r.prix_m2, 'num')
        + td(f'{fmt(r.cout_estime)} €', r.cout_estime, 'num')
        + td(f'{fmt(surface_possible(r.prix_m2, budget))} m²', surface_possible(r.prix_m2, budget), 'num')
        + td(str(r.ventes), r.ventes, 'num')
        + td('Dans le budget' if r.accessible else 'Hors budget', int(r.accessible), 'text',
             'ok' if r.accessible else 'ko')
        + '</tr>'
        for r in result.itertuples())
    if not rows:
        rows = '<tr><td colspan="6">Aucun résultat avec ces filtres. Essayez un seuil de ventes plus bas.</td></tr>'

    notice = ('<div class="warn">MODE DÉMONSTRATION — toutes les ventes, zones, prix et formes sont '
              'fictifs. Ne pas utiliser pour un achat.</div>') if demo else ''
    if error:
        notice += f'<div class="warn">{html.escape(error)}</div>'

    evo_html = ''
    if sales_2023 is not None and sales_2024 is not None:
        evo_html = render_evolution(sales_2023, sales_2024, geo, 'Tous', min_sales)
    elif sales_2023 is None and not demo:
        evo_html = ('<section class="block" id="evolution"><h2>Évolution du marché immobilier 2023→2024</h2>'
                    '<p class="note">Données 2023 indisponibles : la comparaison nécessite de télécharger '
                    'les fichiers DVF 2023 (connexion Internet). Le simulateur 2024 reste pleinement '
                    'utilisable.</p></section>')
    evo_nav = '<a href="#evolution">Évolution 2023–2024</a>' if evo_html else ''

    options = ''.join(f'<option{" selected" if k == kind else ""}>{k}</option>'
                      for k in ('Appartement', 'Maison'))
    form = f'''<form method="get">
<label>Budget (€)<input type="number" name="budget" min="1" max="1000000000" value="{budget:g}" required></label>
<label>Surface (m²)<input type="number" name="surface" min="1" max="10000" step="any" value="{surface:g}" required></label>
<label>Type de bien<select name="kind">{options}</select></label>
<details{" open" if min_sales != 5 else ""}><summary>Options avancées</summary>
<label>Nombre minimal de ventes par zone<input type="number" name="min_sales" min="1" max="1000" value="{min_sales}" required></label>
<p>Une zone n’est classée que si elle compte au moins ce nombre de ventes en 2024. Plus il est élevé, plus les prix sont fiables, mais moins de zones apparaissent.</p></details>
<button>Mettre à jour la carte</button></form>'''
    if standalone:
        form = (f'<p>Scénario de démonstration : {fmt(budget)} € pour {fmt(surface)} m², {kind.lower()}, '
                f'au moins {min_sales} ventes par zone. Pour modifier ces critères, lancez '
                '<code>python main.py --demo</code>.</p>')

    kind_label = 'un appartement' if kind == 'Appartement' else 'une maison'
    verdict = (f'<p class="verdict"><strong>{len(accessible)}</strong> zones sur {len(result)} '
               f'sont dans votre budget.</p>' if len(result) else
               '<p class="verdict">Aucune zone ne compte assez de ventes avec ces critères.</p>')

    return f'''<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ImmoBudget Île-de-France</title><style>{STYLE}</style><script>{get_plotlyjs()}</script></head>
<body>
<header class="band"><div class="wrap"><h1>ImmoBudget Île-de-France</h1>
<p>Où acheter avec votre budget, d’après {"des ventes fictives de démonstration" if demo else "les ventes réelles de logements"}.</p></div></header>
<nav class="menu" aria-label="Sections"><div class="wrap"><a href="#carte">Carte</a><a href="#resultats">Toutes les zones</a><a href="#top10">Zones les plus chères</a>{evo_nav}<a href="#methode">Méthode</a></div></nav>
<main class="wrap">
{notice}
<div class="answer" id="carte">
<div>{form}
<div class="facts"><p>Prix maximal : <b>{fmt(budget / surface)} €/m²</b></p>
<p>Calculé sur {fmt(len(sales))} ventes 2024 (tous types).</p></div></div>
<div>{verdict}<p class="verdict-sub">Pour {kind_label} de {fmt(surface)} m² à {fmt(budget)} €, au prix médian des ventes de 2024.</p>
<div class="frame map-frame">{map_html}{legend}
<p class="hint">{len(mapped)} zones classées avec contours sur {len(result)} zones analysées.</p></div></div>
</div>

<section class="block" id="resultats"><h2>Toutes les zones analysées</h2>
<p class="lead">Coût estimé = prix médian au m² × surface, hors frais de notaire et travaux. Classement par défaut : du moins cher au plus cher.</p>
<div class="tools"><label>Rechercher une commune<input type="search" data-filter="zones-table" placeholder="Ex. Vincennes"></label>
<span id="zones-table-count">{len(result)} zone(s) affichée(s)</span><span>Cliquez sur un en-tête pour trier, et cliquez dans le tableau pour faire défiler toutes les lignes.</span></div>
<div class="scroll frame"><table id="zones-table" class="sortable"><thead><tr>
{th("Commune / zone")}{th("Prix médian / m²", "num")}{th("Coût estimé", "num", "ascending")}{th("Surface pour votre budget", "num")}{th("Ventes", "num")}{th("Budget")}
</tr></thead><tbody>{rows}</tbody></table></div></section>
<section class="block" id="top10"><h2>Les 10 zones les plus chères</h2>
<p class="lead">Prix médian au m², maisons et appartements réunis, quel que soit le type choisi.</p><div class="frame">{chart_html(bar, toolbar=False)}</div></section>
{evo_html}
<section class="block" id="methode"><h2>Méthode et limites</h2>
<p class="lead">Une vente n’est retenue que si elle porte sur un seul logement : les ventes groupées, dont le prix ne peut pas être réparti, sont écartées. Le prix d’une zone est la médiane des prix au m² de ses ventes, hors frais et travaux ; les prix extrêmes sont conservés, la médiane réduit leur influence. Une zone n’est classée qu’à partir du nombre minimal de ventes choisi ; sous 10 ventes, sa médiane reste fragile.</p>
<p class="lead">Les ventes de Pierrefitte-sur-Seine sont regroupées avec Saint-Denis, les deux communes ayant fusionné le 1er janvier 2025. Une estimation fondée sur des ventes passées n’est ni une annonce, ni une expertise du bien.</p>
<p class="lead">Sources : <a href="https://www.data.gouv.fr/datasets/demandes-de-valeurs-foncieres-geolocalisees">Demandes de valeurs foncières (DGFiP, Etalab)</a>, <a href="https://geo.api.gouv.fr/decoupage-administratif/communes">API Découpage administratif</a>, <a href="https://www.insee.fr/fr/metadonnees/geographie/commune-deleguee/93059-pierrefitte-sur-seine">INSEE, fusion de communes</a>.</p>
</section>
<footer>Projet individuel EAR212, Master SEND (CNAM), {VERSION}. Prototype pédagogique en Python, pandas et Plotly.</footer>
</main><script>{SCRIPT}</script></body></html>'''


def make_handler(sales,geo,demo,sales_2023=None,sales_2024=None):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            u = urlparse(self.path)
            if u.path != '/':
                self.send_error(404); return
            q = parse_qs(u.query)
            try:
                budget=float(q.get('budget',['250000'])[0]); surface=float(q.get('surface',['60'])[0]); kind=q.get('kind',['Appartement'])[0]; minimum=int(q.get('min_sales',['5'])[0])
                if kind not in ('Appartement','Maison') or not (1<=minimum<=1000 and 1<=budget<=1e9 and 1<=surface<=10000): raise ValueError('Filtres invalides')
                page=render(sales,geo,demo,budget,surface,kind,minimum,sales_2023=sales_2023,sales_2024=sales_2024)
            except (ValueError,OverflowError):
                page=render(sales,geo,demo,error='Paramètres invalides : valeurs par défaut rétablies.',sales_2023=sales_2023,sales_2024=sales_2024)
            body=page.encode('utf-8'); self.send_response(200); self.send_header('Content-Type','text/html; charset=utf-8'); self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body)
    return Handler

def run_check(sales_2024, geo, demo, sales_2023):
    """Vérification non interactive : tout le traitement d'une requête, sans lancer le serveur.

    Pensée pour un correcteur ou une intégration continue : la commande se termine d'elle-même,
    avec le code 0 si tout s'est bien passé, et lève une erreur sinon.
    """
    page = render(sales_2024, geo, demo, sales_2023=sales_2023, sales_2024=sales_2024)
    render(sales_2024, geo, demo, budget=100000, surface=80, kind='Maison', min_sales=10,
           sales_2023=sales_2023, sales_2024=sales_2024)
    sales = sales_2024 if demo else harmonize_geography(sales_2024, geo)
    result = simulate(commune_stats(sales, 'Appartement', 5), 250000, 60)
    if result.empty or 'ImmoBudget' not in page:
        raise SystemExit('Vérification échouée : aucune zone analysée ou page incomplète.')
    print(f'Mode : {"démonstration (données fictives)" if demo else "réel (DVF)"}')
    print(f'Ventes 2024 retenues : {len(sales_2024)}')
    print(f'Ventes 2023 retenues : {"indisponibles" if sales_2023 is None else len(sales_2023)}')
    print(f'Appartement 60 m², 250 000 € : {int(result.accessible.sum())} zones sur {len(result)} dans le budget')
    if sales_2023 is not None:
        evo = evolution_stats(harmonize_geography(sales_2023, geo), sales, 'Tous', 5)
        if len(evo):
            print(f'Évolution 2023-2024 : {len(evo)} zones comparables, médiane {evo.evolution_pct.median():+.1f} %')
    print(f'Page générée : {len(page) // 1024} Ko')
    print('VÉRIFICATION RÉUSSIE', flush=True)


def main():
    # Console Windows : éviter qu'un caractère non affichable fasse échouer le programme.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors='replace')
        except (AttributeError, ValueError):
            pass
    p=argparse.ArgumentParser(description='ImmoBudget IDF'); p.add_argument('--demo',action='store_true'); p.add_argument('--port',type=int,default=8501); p.add_argument('--export-demo',action='store_true'); p.add_argument('--no-browser',action='store_true')
    p.add_argument('--check',action='store_true',help='Charge les données, construit la page une fois, affiche un résumé et se termine (sans serveur).')
    args=p.parse_args()
    if args.export_demo:
        raw,geo=demo_data(); path=Path(__file__).resolve().parent/'Apercu_demo.html'; path.write_text(render(clean_sales(raw),geo,True,standalone=True),encoding='utf-8'); print(path); return
    try:
        if args.demo:
            raw,geo=demo_data()
            sales_2023 = clean_sales(demo_data_2023(), '2023')
            sales_2024 = clean_sales(raw, '2024')
        else:
            raw_2024, geo = load_real('2024')
            geo = lighten_geojson(geo)   # contours allégés pour l'affichage (fichier source intact)
            sales_2024 = clean_sales(raw_2024, '2024')
            try:
                raw_2023, _ = load_real('2023')
                sales_2023 = clean_sales(raw_2023, '2023')
            except Exception:
                sales_2023 = None
                print('AVERTISSEMENT : données 2023 indisponibles. Le simulateur 2024 reste disponible.', flush=True)
    except Exception as e:
        raise SystemExit(f'Impossible de charger les sources réelles : {e}\nVérifiez votre connexion ou lancez python main.py --demo pour une démonstration fictive.')
    if sales_2024.empty: raise SystemExit('Aucune vente valide après nettoyage.')
    if args.check:
        run_check(sales_2024, geo, args.demo, sales_2023)
        return
    url = f'http://127.0.0.1:{args.port}/'
    server = ThreadingHTTPServer(('127.0.0.1', args.port), make_handler(sales_2024, geo, args.demo, sales_2023, sales_2024))
    info_2023 = 'données 2023 indisponibles' if sales_2023 is None else f'{len(sales_2023)} ventes 2023 retenues'
    print(f'{len(sales_2024)} ventes 2024 retenues, {info_2023}. Ouvrez {url} (Ctrl+C pour quitter).', flush=True)
    if not args.no_browser: webbrowser.open(url)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()

if __name__=='__main__': main()
