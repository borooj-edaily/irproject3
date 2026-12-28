"""Daily histogram and top ten place names."""

FIRST_DAY = "1987-02-26"   # the collection runs from 26 Feb to 20 Oct 1987
LAST_DAY = "1987-10-20"


def build_query(text=None, date_from=None, date_to=None, lat=None, lon=None, radius_km=None):
    """Elasticsearch query for the optional (text, time, place) tuple. Empty parts are skipped."""
    must, flt = [], []
    if text and text.strip():
        must.append({"multi_match": {"query": text.strip(), "fields": ["title^3", "content"]}})
    if date_from or date_to:
        rng = {"format": "yyyy-MM-dd"}
        if date_from:
            rng["gte"] = date_from
        if date_to:
            rng["lte"] = date_to
        flt.append({"range": {"date": rng}})
    if lat is not None and lon is not None:
        flt.append({"geo_distance": {"distance": f"{radius_km or 500}km", "geopoint": {"lat": lat, "lon": lon}}})
    if not must and not flt:
        return {"match_all": {}}
    return {"bool": {"must": must, "filter": flt}}


def docs_over_time(es, index, **query_tuple):
    """Return {'total': n, 'buckets': [{'date': 'yyyy-MM-dd', 'count': n}, ...]} (one bucket per day)."""
    res = es.search(
        index=index,
        size=0,
        track_total_hits=True,
        query=build_query(**query_tuple),
        aggs={
            "per_day": {
                "date_histogram": {
                    "field": "date",
                    "calendar_interval": "1d",
                    "format": "yyyy-MM-dd",
                    "min_doc_count": 0,  # keep empty days so the plot shows the gaps
                    "extended_bounds": {"min": FIRST_DAY, "max": LAST_DAY},
                }
            }
        },
    )
    buckets = [{"date": b["key_as_string"], "count": b["doc_count"]} for b in res["aggregations"]["per_day"]["buckets"]]
    return {"total": res["hits"]["total"]["value"], "buckets": buckets}



def top_places(es,index):
    from geo import country
    response=es.search(index=index,size=0,aggs={
        'mentions':{'nested':{'path':'georeferences'},'aggs':{
            'names':{'terms':{'field':'georeferences.text','size':10,'order':{'articles':'desc'}},
                     'aggs':{'articles':{'reverse_nested':{}},
                             'center':{'geo_centroid':{'field':'georeferences.location'}}}}}},
        'editorial':{'terms':{'field':'places','size':147}}})
    agg=response['aggregations']
    labels=agg['editorial']['buckets']
    rows=[]
    for bucket in agg['mentions']['names']['buckets']:
        name=bucket['key']
        code=country(name)
        count=sum(b['doc_count'] for b in labels if country(b['key'])==code) if code else None
        rows.append(dict(name=name,count=bucket['articles']['doc_count'],location=bucket['center']['location'],
                         label_count=count))
    return dict(places=rows,labels=labels[:10])
