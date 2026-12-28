from elasticsearch import Elasticsearch
import os

es = Elasticsearch(os.getenv("ES_URL","http://127.0.0.1:9211"))
index = 'reuters_ir_1987'
assert es.count(index=index)['count']==21578
for field,expected in [('content_vector',21577),('geopoint',19492),('date',21578),
                       ('georeferences.text',11825),('temporal_expressions.value',15463),
                       ('authors.last_name',875)]:
    query={'exists':{'field':field}}
    if '.' in field:
        query={'nested':{'path':field.split('.')[0],'query':query}}
    got=es.count(index=index,query=query)['count']
    print(field,got)
    assert got==expected,(field,got,expected)
doc=es.get(index=index,id='12793')['_source']
assert 'content_vector' not in doc and 'geopoint' not in doc
assert es.get(index=index,id='1')['_source']['geopoint']['lat']<0
print('PASS index coverage')
