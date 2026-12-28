"""Reuters API and small local search page."""
from pathlib import Path
import os
import sys
from datetime import date
from fastapi import FastAPI,HTTPException,Query
from fastapi.responses import FileResponse
from elasticsearch import Elasticsearch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import analytics
import autocomplete as ac
from ranking import search,analyze

INDEX=os.getenv('ES_INDEX','reuters_ir_1987')
es=Elasticsearch(os.getenv('ES_URL','http://127.0.0.1:9211'),request_timeout=60)
app=FastAPI(title='Reuters 1987')


@app.get('/')
def page():
    return FileResponse(HERE/'index.html')


@app.get('/world.svg')
def world():
    return FileResponse(HERE/'world.svg',media_type='image/svg+xml')


@app.get('/autocomplete')
def autocomplete(q:str='',size:int=Query(10,ge=1,le=10)):
    return {'query':q,'suggestions':ac.suggest(es,INDEX,q,size)}


@app.get('/search')
def ranked(q:str='',time:str='',place:str=''):
    try:
        return search(es,INDEX,q,time,place)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc


@app.get('/top-places')
def top_places():
    return analytics.top_places(es,INDEX)


@app.get('/docs-over-time')
def docs_over_time(q:str='',time:str='',place:str='',date_from:date|None=None,date_to:date|None=None,
                   lat:float|None=Query(None,ge=-90,le=90),lon:float|None=Query(None,ge=-180,le=180),
                   radius_km:float=Query(500,gt=0)):
    try:
        interval,point=analyze(time,place)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
    if (lat is None)!=(lon is None) or (point and lat is not None):
        raise HTTPException(422,'Use a place or a complete coordinate pair.')
    if (date_from and date_to and date_from>date_to) or (interval and (date_from or date_to)):
        raise HTTPException(422,'Use one ordered interval.')
    if interval:
        date_from,date_to=interval
    if point:
        lat,lon=point['lat'],point['lon']
    args=dict(text=q,date_from=str(date_from) if date_from else None,date_to=str(date_to) if date_to else None,
              lat=lat,lon=lon,radius_km=radius_km)
    return {'query':args,**analytics.docs_over_time(es,INDEX,**args)}
