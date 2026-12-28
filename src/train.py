"""Pick a profile on three training topics, without using the evaluation pool."""
from datetime import date
from math import radians,asin,sqrt,sin,cos,exp
from elasticsearch import Elasticsearch
from ranking import search,INDEX,PARAMS
from pathlib import Path
import json

TRAIN=[
    ('coffee','March 1987','London'),
    ('yen dollar','April 1987','Tokyo'),
    ('wheat','June 1987','Chicago')
]
PROFILES=[
    dict(alpha=1,beta=2,gamma=2,delta=2,days=7,km=500),
    dict(alpha=1,beta=6,gamma=6,delta=5,days=10,km=700),
    dict(alpha=1,beta=9,gamma=10,delta=8,days=14,km=1000)
]


def proxy(hit,q,point,month):
    title=hit['title'].lower()
    fraction=sum(w in title for w in q.split())/len(q.split())
    near=0
    if hit.get('geopoint'):
        a,b,c,d=map(radians,[point['lat'],point['lon'],hit['geopoint']['lat'],hit['geopoint']['lon']])
        km=12742*asin(min(1,sqrt(sin((a-c)/2)**2+cos(a)*cos(c)*sin((b-d)/2)**2)))
        near=exp(-0.5*(km/500)**2)
    return fraction*(1+int(hit['date'].startswith(month))+near)/3


if __name__=='__main__':
    es=Elasticsearch('http://127.0.0.1:9211',request_timeout=90)
    results=[]
    for weights in PROFILES:
        values=[]
        for q,t,p in TRAIN:
            result=search(es,INDEX,q,t,p,weights=weights)
            values.append(sum(proxy(h,q,result['point'],result['interval'][0][:7]) for h in result['hits'])/10)
        results.append(dict(weights=weights,values=values,mean=sum(values)/len(values)))
    winner=max(results,key=lambda x:x['mean'])
    print(results)
    Path('eval/training.json').write_text(json.dumps(results,indent=2))
    PARAMS.write_text(json.dumps(winner['weights'],indent=2))
