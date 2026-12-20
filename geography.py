"""Repères géographiques : contours et noms des départements d'Île-de-France.

Les contours départementaux sont reconstitués en fusionnant les contours des communes déjà
téléchargés : aucune source supplémentaire n'est nécessaire. Si la fusion échoue, la carte
reste utilisable, simplement sans ces repères.
"""
from shapely.geometry import shape, Polygon, MultiPolygon
from shapely.ops import unary_union

DEPARTEMENTS = {
    '75': 'Paris', '77': 'Seine-et-Marne', '78': 'Yvelines', '91': 'Essonne',
    '92': 'Hauts-de-Seine', '93': 'Seine-Saint-Denis', '94': 'Val-de-Marne', '95': "Val-d'Oise",
}
# Les départements de petite couronne sont trop petits pour leur nom complet à l'échelle régionale :
# on affiche leur numéro, que les Franciliens utilisent couramment.
PETITE_COURONNE = {'92', '93', '94'}

# Tolérance de fusion (en degrés, environ 20 m) pour refermer les micro-interstices entre communes.
_TOLERANCE = 0.0002

_cache = {}


def _outer_rings(geom):
    """Anneaux extérieurs d'un polygone ou multipolygone, sans les petits îlots parasites."""
    polygons = [geom] if isinstance(geom, Polygon) else list(getattr(geom, 'geoms', []))
    if not polygons:
        return []
    largest = max(p.area for p in polygons)
    return [p.exterior for p in polygons if p.area >= largest * 0.01]


def departement_overlay(geo):
    """Retourne les contours et étiquettes des départements présents dans les contours fournis.

    Résultat : dict avec `lon` et `lat` (polylignes séparées par None, pour une trace Plotly)
    et `labels` (liste de tuples code, texte, lon, lat). Calculé une seule fois par jeu de contours.
    """
    key = id(geo)
    if key in _cache:
        return _cache[key]
    groups = {}
    for feature in geo.get('features', []):
        code = str(feature.get('properties', {}).get('code', ''))
        dep = code[:2]
        if dep not in DEPARTEMENTS or not feature.get('geometry'):
            continue
        try:
            groups.setdefault(dep, []).append(shape(feature['geometry']))
        except Exception:
            continue
    lon, lat, labels = [], [], []
    for dep in sorted(groups):
        try:
            merged = unary_union([g.buffer(_TOLERANCE) for g in groups[dep]]).buffer(-_TOLERANCE)
        except Exception:
            continue
        if merged.is_empty:
            continue
        for ring in _outer_rings(merged):
            xs, ys = ring.simplify(0.0005).xy
            lon.extend(list(xs) + [None])
            lat.extend(list(ys) + [None])
        point = merged.representative_point() if dep != '75' else merged.centroid
        text = dep if dep in PETITE_COURONNE else DEPARTEMENTS[dep]
        labels.append((dep, text, point.x, point.y))
    result = {'lon': lon, 'lat': lat, 'labels': labels}
    _cache[key] = result
    return result


def geo_bounds(geo):
    """Emprise (lon_min, lat_min, lon_max, lat_max) de toutes les coordonnées des contours.

    Renvoie None si le GeoJSON est vide ou sans géométrie exploitable.
    """
    min_lon = min_lat = float('inf')
    max_lon = max_lat = float('-inf')
    found = False
    for feature in geo.get('features', []):
        geometry = feature.get('geometry')
        if not geometry:
            continue
        try:
            geom = shape(geometry)
        except Exception:
            continue
        if geom.is_empty:
            continue
        bounds = geom.bounds  # (minx, miny, maxx, maxy)
        min_lon = min(min_lon, bounds[0])
        min_lat = min(min_lat, bounds[1])
        max_lon = max(max_lon, bounds[2])
        max_lat = max(max_lat, bounds[3])
        found = True
    return (min_lon, min_lat, max_lon, max_lat) if found else None


def _round(coords, digits):
    if coords and isinstance(coords[0], (int, float)):
        return [round(coords[0], digits), round(coords[1], digits)]
    return [_round(c, digits) for c in coords]


def lighten_geojson(geo, tolerance=0.00005, digits=5):
    """Copie allégée des contours pour l'affichage : simplification d'environ 5 m, coordonnées
    arrondies au mètre, seules les propriétés `code` et `nom` conservées. Le contour global de
    Paris est retiré quand les arrondissements sont présents.

    Le fichier téléchargé n'est pas modifié. Une commune dont la géométrie ne peut pas être
    simplifiée est gardée telle quelle.
    """
    from shapely.geometry import mapping
    codes = {str(f.get('properties', {}).get('code', '')) for f in geo.get('features', [])}
    # Le contour global de Paris (75056) recouvre ses 20 arrondissements, qui portent les ventes :
    # le garder ferait afficher « Paris, non classée » au survol à la place de l'arrondissement.
    paris_global = '75056' if any(c.startswith('751') for c in codes) else None
    features = []
    for feature in geo.get('features', []):
        props = feature.get('properties', {})
        if str(props.get('code', '')) == paris_global:
            continue
        geometry = feature.get('geometry')
        try:
            simple = mapping(shape(geometry).simplify(tolerance, preserve_topology=True))
            geometry = {'type': simple['type'], 'coordinates': _round(simple['coordinates'], digits)}
        except Exception:
            pass
        features.append({'type': 'Feature', 'geometry': geometry,
                         'properties': {'code': props.get('code'), 'nom': props.get('nom')}})
    return {'type': 'FeatureCollection', 'features': features}
