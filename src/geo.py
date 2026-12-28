"""Offline gazetteer. No editorial labels enter mention recognition."""
from collections import defaultdict
from functools import lru_cache
import re
import unicodedata
import geonamescache
from countryinfo import CountryInfo


def key(s):
    s = re.sub(r"^the\s+", "", s.strip(), flags=re.I).lower().replace(".", "").replace("-", " ")
    return ''.join(c for c in unicodedata.normalize('NFD',s) if not unicodedata.combining(c))


ALIASES = dict(usa='US', us='US', uk='GB', britain='GB', england='GB', uae='AE',
               ussr='RU', burma='MM', kampuchea='KH', zaire='CD', yugoslavia='RS',
               czechoslovakia='CZ', swaziland='SZ', antigua='AG', turkey='TR')
ALIASES.update({'soviet union':'RU','west germany':'DE','east germany':'DE',
                'great britain':'GB','ivory coast':'CI','south korea':'KR','north korea':'KP',
                'yemen arab republic':'YE','yemen demo republic':'YE','trinidad tobago':'TT',
                'us virgin islands':'VI','united states of america':'US','holland':'NL',
                'west german':'DE','peoples republic of china':'CN','congo':'CG'})
# Approximate representative points for non-city features and historical spellings.
SPECIAL = {
    'bahia':('Bahia','BR',-12.29,-41.70), 'persian gulf':('Persian Gulf',None,26,52),
    'wall street':('Wall Street','US',40.707,-74.011),
    'white house':('White House','US',38.8977,-77.0365),
    'north sea':('North Sea',None,56,3),'suez canal':('Suez Canal','EG',30.5,32.35),
    'new york':('New York','US',40.713,-74.006),'washington':('Washington','US',38.907,-77.037),
    'salvador':('Salvador','BR',-12.97,-38.50),'frankfurt':('Frankfurt','DE',50.11,8.68),
    'peking':('Beijing','CN',39.90,116.41),'california':('California','US',37.25,-119.5),
    'texas':('Texas','US',31,-99),'florida':('Florida','US',28,-82),
    'illinois':('Illinois','US',40,-89),'ohio':('Ohio','US',40,-83),
    'new jersey':('New Jersey','US',40,-74.5),'georgia':('Georgia','US',32.7,-83.4),
    'hong kong':('Hong Kong','HK',22.32,114.17),'tokyo':('Tokyo','JP',35.68,139.69)
}


@lru_cache(None)
def gazetteer():
    gc = geonamescache.GeonamesCache()
    countries = dict(ALIASES)
    points = {'VI':('U.S. Virgin Islands','VI',18.34,-64.93)}
    for iso,c in gc.get_countries().items():
        countries[key(c['name'])] = iso
        try:
            lat,lon = CountryInfo(iso).latlng()
            points[iso] = (c['name'],iso,lat,lon)
        except (ValueError,KeyError,TypeError,IndexError):
            pass
    cities = defaultdict(list)
    for c in gc.get_cities().values():
        cities[key(c['name'])].append((c['population'],(c['name'],c['countrycode'],c['latitude'],c['longitude'])))
    names = set(countries) | set(SPECIAL)
    names -= {'us','uk','usa','uae','ussr','west german','turkey','chad','jordan','antigua'}
    pattern = '|'.join(re.escape(k).replace(r'\ ', '[ -]') for k in sorted(names,key=lambda n:(-len(n),n)))
    regex = re.compile(r'(?<!\w)(?:(?i:'+pattern+r')|U\.?S\.?(?:A\.?)?|U\.?K\.?|UAE|USSR)(?!\w)')
    return countries, points, cities, regex


def country(label):
    return gazetteer()[0].get(key(label))


def resolve(name, context='', hints=(), city=False):
    countries,points,cities,_ = gazetteer()
    k = key(name)
    if k=='georgia' and re.search(r'\b(Tbilisi|Caucasus|Soviet|USSR|Black Sea|republic of Georgia)\b',context,re.I):
        return ('Georgia','GE',42,43.5)
    if k in SPECIAL:
        return SPECIAL[k]
    if not city and k in countries:
        return points.get(countries[k])
    if cities.get(k):
        return max(cities[k],key=lambda c:(c[0]*(5 if c[1][1] in hints else 1),c[0]))[1]
    return None


def location(record):
    return dict(lat=record[2],lon=record[3])


def mentions(doc, title_length):
    text = doc.text
    pattern = gazetteer()[3]
    spans = [(e.start_char,e.end_char) for e in doc.ents if e.label_ in ('GPE','LOC','FAC')]
    spans += [m.span() for m in pattern.finditer(text) if not m.group().islower()]
    hints = {country(text[i:j]) for i,j in spans} - {None}
    used = set()
    groups = {}
    for i,j in sorted(set(spans),key=lambda x:x[0]-x[1]):
        raw = text[i:j]
        if i in used or j-1 in used or raw in ('us','May','Fed','Bank','March','April','June','China Bank'):
            continue
        place = resolve(raw,text,hints)
        if not place:
            continue
        used.update(range(i,j))
        item = groups.setdefault(place,dict(text=place[0],location=location(place),country=place[1],
                                            title_count=0,body_count=0))
        item['title_count' if i<title_length else 'body_count'] += 1
    return list(groups.values())


def representative(a, refs):
    name = a['dateline'].split(',')[0].strip()
    if name:
        point = resolve(name,a['title']+' '+a['content'],{r['country'] for r in refs},city=True)
        if point:
            return location(point),'dateline'
    best = max(refs,key=lambda r:r['body_count'],default=None)
    if best and best['body_count']:
        return best['location'],'body'
    if a['places']:
        point = gazetteer()[1].get(country(a['places'][0]))
        if point:
            return location(point),'places'
    return None,'none'
