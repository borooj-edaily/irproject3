"""Build annotation worksheets and score the supplied extraction references."""
from pathlib import Path
import json
import random
import re
from datetime import datetime
from collections import Counter
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.datavalidation import DataValidation
from geo import country
from temporal import bounds

DATA = Path('data')


def records(name):
    with (DATA/name).open(encoding='utf8') as file:
        return {row['id']:row for row in map(json.loads,file)}


def worksheet(name,header,widths,rows,instructions,grades=False):
    path = DATA/name
    if path.exists():
        raise FileExistsError(f'Preserving existing labels in {path}')
    wb=Workbook()
    sheet=wb.active
    sheet.title='Review'
    sheet.freeze_panes='C2'
    sheet.append(header)
    for row in rows:
        sheet.append(row)
    for column,width in zip(sheet.columns,widths):
        sheet.column_dimensions[column[0].column_letter].width=width
        for cell in column:
            cell.alignment=Alignment(wrap_text=True,vertical='top')
            if isinstance(cell.value,str):
                cell.data_type='s'
            if cell.row==1:
                cell.font=Font(color='FFFFFF',bold=True)
                cell.fill=PatternFill('solid',fgColor='123653')
            elif cell.column==2:
                cell.fill=PatternFill('solid',fgColor='FFF0B8')
                cell.number_format='General' if grades else '@'
            else:
                sheet.row_dimensions[cell.row].height=180
    sheet.auto_filter.ref=sheet.dimensions
    if grades:
        dv=DataValidation(type='list',formula1='"0,1,2"',showErrorMessage=True)
        sheet.add_data_validation(dv)
        dv.add(f'B2:B{sheet.max_row}')
    guide=wb.create_sheet('Instructions')
    guide.column_dimensions['A'].width=125
    for s in instructions:
        guide.append([s])
    wb.save(path)


def temporal_form(docs):
    ids=random.Random(2026).sample(list(docs),50)
    worksheet('time50.xlsx',['NEWID','Gold expressions','Date','Title','Content'],[11,43,23,40,95],
              [(i,None,docs[i]['date'],docs[i]['title'],docs[i]['content']) for i in ids],
              ['Badri | Highlighted column only. Read title and body. Count repeated fallback title once.',
               'Enter one occurrence per line with Alt+Enter. Use the exact text, a pipe, then ISO value.',
               'last year|1986','early January|1987-01-05','the week ended February 22|1987-02-16|1987-02-22',
               'Use YYYY or YYYY-MM for a whole year or month. Use NONE when there are no mentions.',
               'Use the publication date as anchor. Expand long cells in the formula bar.'])


def geo_metrics(docs,extra):
    tp=pred=gold=empty=0
    errors=[]
    ids=random.Random(21578).sample(list(docs),500)
    for i in ids:
        actual={country(p) for p in docs[i]['places']}
        assert None not in actual
        found={p['country'] for p in extra[i]['georeferences']} - {None}
        tp+=len(actual & found)
        pred+=len(found)
        gold+=len(actual)
        empty+=not actual
        if actual!=found:
            errors.append([i,sorted(actual),sorted(found)])
    return dict(n=len(ids),empty=empty,tp=tp,predicted=pred,labels=gold,
                precision=tp/pred,recall=tp/gold,f1=2*tp/(pred+gold),examples=errors[:6])


def temporal_metrics(extra):
    sheet=load_workbook(DATA/'time50.xlsx',data_only=True).active
    labels={str(row[0]):row[1] for row in list(sheet.values)[1:]}
    if set(labels)!=set(random.Random(2026).sample(list(extra),50)):
        raise ValueError('Unexpected sample IDs')
    if not all(labels.values()):
        return None
    return score_times(extra,labels)


def time_key(item):
    """Keep durations and clock times distinct from calendar dates."""
    value = item['value']
    if not item.get('end'):
        if re.fullmatch(r'P(?:\d+[YMWD]|T\d+[HMS])', value):
            return ('duration', value)
        if 'T' in value:
            return ('datetime', datetime.fromisoformat(value).isoformat())
    return bounds(item)


def score_times(extra,labels):
    total=found=correct=pred=0
    for i,value in labels.items():
        gold=Counter()
        for line in str(value).splitlines():
            if line.strip()=='NONE':
                continue
            text,start,*end=[s.strip() for s in line.split('|')]
            if len(end)>1 or not text:
                raise ValueError(i)
            gold[(text,*time_key(dict(value=start,end=end[0]) if end else dict(value=start)))]+=1
        system=Counter((t['text'],*time_key(t)) for t in extra[i]['temporal_expressions'])
        total+=gold.total()
        pred+=system.total()
        found+=(Counter(k[0] for k in gold.elements()) & Counter(k[0] for k in system.elements())).total()
        correct+=(gold & system).total()
    return dict(gold=total,detected=found,normalized=correct,predicted=pred)


if __name__=='__main__':
    docs=records('articles.jsonl')
    if not (DATA/'time50.xlsx').exists():
        temporal_form(docs)
    print('Temporal sample',load_workbook(DATA/'time50.xlsx').active.max_row-1)
    if (DATA/'extracted.jsonl').exists():
        extra=records('extracted.jsonl')
        assert docs.keys()==extra.keys() and len(extra)==21578
        scores=dict(geo=geo_metrics(docs,extra),time=temporal_metrics(extra))
        print(scores)
        Path('eval/extraction.json').write_text(json.dumps(scores,indent=2))

