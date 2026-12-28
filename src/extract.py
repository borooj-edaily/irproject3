import argparse
import json
from pathlib import Path
from collections import Counter
import geo
from geo import mentions, resolve, country, gazetteer
from temporal import extract_time, bounds


def joined(a):
    title,body = a['title'],a['content']
    if body==title or (a['doc_type']=='UNPROC' and body.lstrip('< ').startswith(title)):
        return body
    return (title+'\n'+body).strip()


def run(sample=False):
    import spacy
    articles = list(map(json.loads,Path('data/articles.jsonl').read_text('utf8').splitlines()))
    assert len(articles)==21578 and {int(a['id']) for a in articles}==set(range(1,21579))
    if sample:
        articles = articles[:95]+[articles[i-1] for i in (99,12793,14725,17192,21578)]
    nlp = spacy.load('en_core_web_lg',enable=['ner'])
    assert 'ner' in nlp.pipe_names
    file = Path('data/sample.jsonl' if sample else 'data/extracted.jsonl')
    # A5 can supply geo.representative when the indexing component is present.
    representative = getattr(geo, 'representative', None)
    counts = Counter()
    print('Missing countries:',sorted({s for a in articles for s in a['places'] if country(s) not in gazetteer()[1]}))
    with file.with_suffix('.tmp').open('w',encoding='utf8') as out:
        for i,(a,doc) in enumerate(zip(articles,nlp.pipe(map(joined,articles),batch_size=48),strict=True),1):
            refs = mentions(doc,len(a['title']))
            times = extract_time(doc.text,a['date'])
            for t in times:
                assert bounds(t)[0]<=bounds(t)[1]
            for r in refs:
                assert abs(r['location']['lat'])<=90 and abs(r['location']['lon'])<=180
            row = dict(id=a['id'],georeferences=refs,temporal_expressions=times)
            if representative is not None:
                point,source = representative(a,refs)
                row.update(geopoint=point,geopoint_source=source)
                counts.update([source])
            if a['id']=='1':
                print([r['text'] for r in refs],times[:4])
                assert any(r['text']=='Bahia' for r in refs)
                assert any(bounds(t)==('1987-02-16','1987-02-22') for t in times)
            if a['id']=='12793':
                assert not refs and not times
            counts['with_time'] += bool(times)
            counts['with_geo'] += bool(refs)
            out.write(json.dumps(row)+'\n')
            if i%1000==0:
                print(i,flush=True)
    assert resolve('Georgia','Tbilisi')[1]=='GE' and resolve('Georgia','Atlanta')[1]=='US'
    assert resolve('Persian Gulf')[2:]==(26,52)
    file.with_suffix('.tmp').replace(file)
    print('PASS',i,counts)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--sample',action='store_true')
    run(parser.parse_args().sample)
