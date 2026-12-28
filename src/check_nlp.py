from temporal import extract_time, bounds
from geo import representative, resolve, mentions
from extract import joined
import json
from pathlib import Path


def check():
    ref='1987-02-26'
    for text,expected in [('last Tuesday','1987-02-24'),('next month','1987-03'),
                          ('last year','1986'),('early January','1987-01-05'),
                          ('February 22','1987-02-22'),('15 June 1987','1987-06-15'),
                          ('February 1987','1987-02'),('April 1987','1987-04')]:
        assert extract_time(text,ref)==[dict(text=text,value=expected)],text
    for text,dates in [('last week of March 1987',('1987-03-25','1987-03-31')),
                       ('the week ended February 22',('1987-02-16','1987-02-22'))]:
        item, = extract_time(text,ref)
        assert bounds(item)==dates
    assert not extract_time('February 30',ref)
    docs = list(map(json.loads,Path('data/articles.jsonl').read_text('utf8').splitlines()))
    assert docs[17191]['date'].endswith('05:12:19')
    assert not joined(docs[12792]) and not docs[14724]['dateline']
    for a in docs:
        if a['doc_type']=='BRIEF':
            assert joined(a)==a['title']
        if a['doc_type']=='UNPROC':
            assert joined(a)==a['content']
    assert resolve('Georgia','Atlanta')[1]=='US'
    assert resolve('Georgia','Tbilisi')[1]=='GE'
    assert resolve('Persian Gulf')[2:]==(26,52)
    assert resolve('London')[1]=='GB'
    sample=dict(dateline='',places=['usa'])
    assert representative(sample,[])[1]=='places'
    assert representative(sample,[dict(body_count=2,location=1),dict(body_count=3,location=2)])==(2,'body')
    print('PASS NLP regression')


if __name__=='__main__':
    check()
