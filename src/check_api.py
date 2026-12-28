"""Exercise the real local HTTP server and indexed corpus."""
import json
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError

BASE='http://127.0.0.1:8011'


def get(path,**params):
    with urlopen(BASE+path+'?'+urlencode(params),timeout=90) as r:
        return json.load(r)


def check():
    for path in ['/','/world.svg']:
        assert len(urlopen(BASE+path).read())>1000
    for q in ['co','coc','cocao','opec oil']:
        titles=get('/autocomplete',q=q)['suggestions']
        assert len(titles)==len(set(titles))==(0 if q=='co' else 10)
        if q!='co':
            assert any(('OPEC' if q=='opec oil' else 'COCOA') in t for t in titles)
        print(q,titles[:2])
    geo=get('/top-places')
    assert len(geo['places'])==10
    print(geo)
    charts=[]
    for opts in [{},{'q':'crude oil'},{'q':'crude oil','place':'Persian Gulf'},
                 {'time':'April 1987'},{'q':'crude oil','time':'March 1987','place':'Persian Gulf'}]:
        daily=get('/docs-over-time',**opts)
        days=daily['buckets']
        assert len(days)==237 and sum(d['count'] for d in days)==daily['total']
        assert days[0]['date']=='1987-02-26' and days[-1]['date']=='1987-10-20'
        assert not any(d['count'] for d in days if d['date'].startswith('1987-05'))
        charts.append(daily)
        print(opts,daily['total'])
    assert charts[0]['total']==21578 and charts[3]['total']==5661
    assert 0<charts[2]['total']<=charts[1]['total']
    queries=json.loads(Path('eval/queries.json').read_text('utf-8-sig'))[:5]
    for q,t,p in queries+[['','',''],['','','London'],['','April 1987',''],['coffee','','']]:
        data=get('/search',q=q,time=t,place=p)
        assert len(data['hits'])==10
        assert all(h['score']>=0 for h in data['hits'])
        print(q,t,p,data['hits'][0]['id'])
    for params in [dict(time='nonsense'),dict(place='UnknownXX')]:
        try:
            get('/search',**params)
            raise AssertionError('Invalid tuple accepted')
        except HTTPError as e:
            assert e.code==422
    Path('data/services-test.json').write_text(json.dumps(dict(geo=geo,charts=charts),indent=2))
    print('PASS services')


if __name__=='__main__':
    check()
