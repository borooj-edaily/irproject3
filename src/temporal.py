"""Deterministic Reuters date grammar, shared by indexing and search."""
import calendar
import re
from datetime import date, timedelta
from dateutil.relativedelta import relativedelta

MONTH = '|'.join(list(calendar.month_name)[1:] + ['Sept'] + list(calendar.month_abbr)[1:])
DAY = '|'.join(calendar.day_name)
YEAR = r'(?:19|20)\d{2}'
NUM = r'(?:0?[1-9]|[12]\d|3[01])'
PATTERN = re.compile(
    rf'\b(?:\d{{4}}-\d{{2}}-\d{{2}}|today|tomorrow|yesterday|'
    rf'(?:(?:last|next|this|previous)\s+)?(?:{DAY})|'
    rf'(?:last|next|this|previous)\s+(?:week(?! of)|month|year)|'
    rf'(?:(?:the )?week (?:ended|ending) |(?:early|mid|late)[ -]|(?:first|last) week of )?'
    rf'(?:(?:{NUM})(?:st|nd|rd|th)? )?(?:{MONTH})\.?(?: {NUM}(?:st|nd|rd|th)?)?(?:,? {YEAR})?|{YEAR})\b', re.I)
MONTHS = {m[:3].lower(): i for i,m in enumerate(calendar.month_name) if i}
WEEKDAYS = [s.lower() for s in calendar.day_name]


def normalize(text, base):
    s = text.lower().replace(',', '').replace('.', '')
    words = s.split()
    shift = {'previous':-1, 'last':-1, 'next':1, 'this':0}.get(words[0], 0)
    if s in ('today','yesterday','tomorrow'):
        return base + timedelta(days={'today':0,'yesterday':-1,'tomorrow':1}[s]), None
    if words[-1] in WEEKDAYS:
        delta = WEEKDAYS.index(words[-1]) - base.weekday()
        if words[0] == 'next':
            delta = delta % 7 or 7
        elif words[0] != 'this':
            delta = -((-delta) % 7 or (7 if shift else 0))
        return base + timedelta(days=delta), None
    if words[-1] == 'week':
        start = base + timedelta(days=7*shift-base.weekday())
        return start, start+timedelta(days=6)
    if words[-1] == 'year':
        return str(base.year+shift), None
    if words[-1] == 'month':
        return (base+relativedelta(months=shift)).isoformat()[:7], None
    if s.isdigit():
        return s, None
    if re.fullmatch(r'\d{4}-\d\d-\d\d',s):
        return date.fromisoformat(s), None
    m = next(MONTHS[w[:3]] for w in s.replace('-', ' ').split() if w[:3] in MONTHS)
    nums = [int(n) for n in re.findall(r'\d+',s)]
    year = next((n for n in nums if n>31),base.year)
    last = calendar.monthrange(year,m)[1]
    if 'week of' in s:
        start = date(year,m,last-6 if s.startswith('last') else 1)
        return start,start+timedelta(days=6)
    day = next((n for n in nums if n<=31),None)
    for prefix,d in [('early',5),('mid',15),('late',25)]:
        if s.startswith(prefix):
            day = d
    if not day:
        return f'{year}-{m:02}', None
    result = date(year,m,day)
    if 'week end' in s:
        return result-timedelta(days=6),result
    return result,None


def extract_time(text, reference):
    base = date.fromisoformat(reference[:10])
    result = []
    for match in PATTERN.finditer(text):
        raw = match.group()
        if raw == 'may' or (raw == 'May' and text[match.end():].startswith(' be ')):
            continue
        try:
            start,end = normalize(raw,base)
        except ValueError:
            continue
        item = dict(text=raw,value=str(start))
        if end:
            item['end'] = str(end)
        result.append(item)
    return result


def bounds(item):
    value = item['value']
    start = date.fromisoformat(value+'-01'* (2-value.count('-')))
    if len(value)==4:
        return str(start), value+'-12-31'
    if len(value)==7:
        return str(start), value+'-'+str(calendar.monthrange(start.year,start.month)[1])
    return value,item.get('end',value)
