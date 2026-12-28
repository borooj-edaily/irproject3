"""Build an offline map from the same local country data as the geocoder."""
from countryinfo import CountryInfo
import geonamescache
from pathlib import Path

paths=[]
for code in geonamescache.GeonamesCache().get_countries():
    try:
        features=CountryInfo(code).geo_json()['features']
    except (KeyError,TypeError,ValueError):
        continue
    for feature in features:
        geom=feature['geometry']
        coords=geom['coordinates']
        for polygon in coords if geom['type']=='MultiPolygon' else [coords]:
            rings=[]
            for ring in polygon:
                rings.append('M'+' '.join(f'{(lon+180)*3:.1f},{(90-lat)*3:.1f}' for lon,lat in ring)+'Z')
            paths.append('<path d="' + ''.join(rings) + '"/>')
assert len(paths)>100
Path('src/world.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 540" fill="#b8d2cc" stroke="#f5fbfa" stroke-width=".8" fill-rule="evenodd">'+''.join(paths)+'</svg>')
