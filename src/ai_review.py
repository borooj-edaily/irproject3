"""Score the separate AI review. Never read or replace student judgments."""
from pathlib import Path
import json
import random
from collections import Counter
from evaluate import evaluate, keys, POOL
from labels import records, score_times
from extract import joined

ROOT = Path('eval/ai_review')


def main():
    docs = records('articles.jsonl')
    extra = records('extracted.jsonl')
    times = json.loads((ROOT/'time50.json').read_text())
    if set(times) != set(random.Random(2026).sample(list(docs), 50)):
        raise ValueError('Unexpected sample')
    for i, labels in times.items():
        words = Counter(x.split('|')[0] for x in labels.splitlines() if x != 'NONE')
        for word, count in words.items():
            if joined(docs[i]).count(word) < count:
                raise ValueError((i, word))
    runs = json.loads(POOL.read_text())
    grades = json.loads((ROOT/'qrels.json').read_text())
    scores = {(q,i):g for q, group in grades.items() for i,g in group.items()}
    if set(scores) != set(keys(runs)) or set(scores.values()) != {0,1,2}:
        raise ValueError('Check pool membership and grades')
    result = dict(source='AI review only. No human labels.',
                  time=score_times(extra,times), variants=evaluate(runs,scores))
    (ROOT/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result['time'])
    for v,stats in result['variants'].items():
        print(v,stats['mean'])
    for q in runs:
        print(q, *[round(result['variants'][v]['queries'][q][2],3) for v in 'AD'])


if __name__ == '__main__':
    main()
