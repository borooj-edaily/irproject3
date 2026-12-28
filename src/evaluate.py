"""Pool top 20 within each query, then measure only complete human judgments."""
import json
from math import log2
from pathlib import Path
from random import Random
from openpyxl import load_workbook
from elasticsearch import Elasticsearch
from labels import worksheet,records,DATA
from ranking import search,INDEX

QUERIES=json.loads(Path('eval/queries.json').read_text('utf-8-sig'))
POOL=Path('eval/runs.json')
REVIEWERS=['Badri','Brooj']


def build():
    es=Elasticsearch('http://127.0.0.1:9211',request_timeout=90)
    runs={}
    for n,query in enumerate(QUERIES,1):
        variants={}
        for v in 'ABCD':
            result=search(es,INDEX,*query,variant=v,size=20)
            ids=[h['id'] for h in result['hits']]
            assert len(set(ids))==len(ids) and ids
            variants[v]=ids
        runs[str(n)]=variants
        print(n,[len(v) for v in variants.values()],flush=True)
    POOL.write_text(json.dumps(runs,indent=2))
    return runs


def keys(runs):
    return [(q,i) for q,variants in runs.items() for i in sorted(set().union(*variants.values()),key=int)]


def judgments(runs):
    docs=records('articles.jsonl')
    pairs=keys(runs)
    Random(1987).shuffle(pairs)
    scores={}
    for n,name in enumerate(REVIEWERS):
        path=DATA/f'{name}.xlsx'
        part=sorted(pairs[n::2],key=lambda x:int(x[0]))
        if not path.exists():
            worksheet(path.name,['Q','Grade','NEWID','Text | Time | Place','Publication','Dateline','Title','Body'],
                      [6,9,10,30,21,22,40,95],
                      [(q,None,i,' | '.join(s or '-' for s in QUERIES[int(q)-1]),docs[i]['date'],docs[i]['dateline'],
                        docs[i]['title'],docs[i]['content']) for q,i in part],
                      [name+' | Grade each row in column B. Read the full text by expanding the formula bar.',
                       '0 = irrelevant. 1 = partly relevant. 2 = fully meets all specified components.',
                       'Ignore empty components. Assess time against publication and place against the report location and events.',
                       'Do not change Q or NEWID. No ranking or variant is shown.'],grades=True)
        rows=list(load_workbook(path,data_only=True).active.values)[1:]
        if sorted((str(r[0]),str(r[2])) for r in rows)!=sorted(part):
            raise ValueError('Pool changed. Preserve previous labels and reconcile by Q, NEWID.')
        for q,grade,i,*_ in rows:
            if grade is not None:
                if str(grade) not in ('0','1','2'):
                    raise ValueError((name,q,i,grade))
                scores[str(q),str(i)]=int(grade)
        print(name,len(part))
    print(len(scores),'graded of',len(pairs))
    return scores


def metrics(ids,gold):
    # Unretrieved relevant documents count against AP. Missing ranks contribute zero.
    gains=[gold[i] for i in ids]
    total=sum(g>0 for g in gold.values())
    relevant=0
    ap=0
    for k,g in enumerate(gains,1):
        if g>0:
            relevant+=1
            ap+=relevant/k
    def dcg(values):
        return sum((2**g-1)/log2(k+2) for k,g in enumerate(values[:10]))
    ideal=dcg(sorted(gold.values(),reverse=True))
    return [sum(g>0 for g in gains[:10])/10,ap/max(total,1),dcg(gains)/ideal if ideal else 0]


def evaluate(runs,scores):
    results={}
    for v in 'ABCD':
        by_query={}
        for q,variants in runs.items():
            gold={i:g for (qid,i),g in scores.items() if qid==q}
            by_query[q]=metrics(variants[v],gold)
        results[v]=dict(mean=[sum(col)/len(runs) for col in zip(*by_query.values())],queries=by_query)
    return results


if __name__=='__main__':
    runs=json.loads(POOL.read_text()) if POOL.exists() else build()
    scores=judgments(runs)
    if len(scores)==len(keys(runs)):
        results=evaluate(runs,scores)
        Path('eval/metrics.json').write_text(json.dumps(results,indent=2))
        Path('eval/qrels.json').write_text(json.dumps([[q,i,g] for (q,i),g in scores.items()]))
        print({v:d['mean'] for v,d in results.items()})
    else:
        print('Waiting for complete judgments. No quality scores reported.')
