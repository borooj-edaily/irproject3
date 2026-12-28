"""Shared tuple analysis and fixed ranking variants."""
from datetime import date
from functools import lru_cache
import json
from pathlib import Path
from geo import resolve,location
from temporal import extract_time,bounds
from vectors import encode

INDEX='reuters_ir_1987'
PARAMS=Path(__file__).with_name('weights.json')


def analyze(time='',place='',reference='1987-10-20'):
    interval=point=None
    if time and time.strip():
        dates=extract_time(time.strip(),reference)
        if not dates or len(dates)>2:
            raise ValueError('Enter a date, month, year or date interval.')
        interval=bounds(dates[0])[0],bounds(dates[-1])[1]
        if interval[0]>interval[1]:
            raise ValueError('Reversed date interval')
    if place and place.strip():
        record=resolve(place,place)
        if not record:
            raise ValueError('Unknown place. Try a city or country name.')
        point=location(record)
    return interval,point


@lru_cache(maxsize=64)
def embedding(q):
    return encode([q])[0].tolist()


SCRIPT="""
double score = params.alpha * _score;
if (params.v != null && doc['content_vector'].size() > 0) {
    score += params.beta * (1.0 + cosineSimilarity(params.v, 'content_vector'));
}
if (params.day != null) {
    double d = (doc['date'].value.toInstant().toEpochMilli()/86400000.0 - params.day)/params.days;
    score += params.gamma * Math.exp(-0.5*d*d);
}
if (params.point != null && doc['geopoint'].size() > 0) {
    double km = doc['geopoint'].arcDistance(params.point.lat,params.point.lon)/1000.0;
    double z = km / params.km;
    score += params.delta * Math.exp(-0.5*z*z);
}
return Math.max(0.0,score);
"""


def search(es,index,q='',time='',place='',variant='D',size=10,weights=None):
    interval,point=analyze(time,place)
    q=(q or '').strip()
    params=dict(weights or json.loads(PARAMS.read_text(encoding='utf-8-sig')))
    params.update(v=None,day=None,point=None)
    lexical={'multi_match':{'query':q,'fields':['title^3','content']}}
    if q and variant in ('B','D'):
        params['v']=embedding(q)
    if variant in ('C','D'):
        params['point']=point
        if interval:
            first,last=map(date.fromisoformat,interval)
            params['day']=(first-date(1970,1,1)).days+((last-first).days+1)/2
    # No text means zero lexical score. A/B ties follow the single shard's doc order.
    if q and variant in ('A','C'):
        base=lexical
    else:
        base={'bool':{'filter':[{'match_all':{}}],'should':[lexical] if q else [],'minimum_should_match':0}}
    query={'script_score':{'query':base,'script':{'source':SCRIPT,'params':params}}}
    response=es.search(index=index,query=query,size=size,sort=[{'_score':'desc'},{'_doc':'asc'}],
                       source=['title','date','dateline','geopoint','content'])
    hits=[]
    for hit in response['hits']['hits']:
        doc=hit['_source']
        hits.append(dict(id=hit['_id'],score=hit['_score'],**doc))
    return dict(interval=interval,point=point,hits=hits)
