"""Rebuild the course report and ten-minute deck from the measured runs."""
import json
import sys
from pathlib import Path
from textwrap import shorten
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit
from pptx import Presentation
from pptx.util import Inches,Pt
from pptx.dml.color import RGBColor
from labels import records

def read(file):
    return json.loads(Path(file).read_text('utf-8-sig'))

docs=records('articles.jsonl')
runs=read('eval/runs.json')
queries=read('eval/queries.json')
ex=read('eval/extraction.json')
services=read('eval/services.json')
metrics=read('eval/metrics.json') if Path('eval/metrics.json').exists() else None
ai_review = '--ai-review' in sys.argv
if ai_review:
    review=read('eval/ai_review/results.json')
    metrics=review['variants']
    ex['time']=review['time']
pending=not metrics or ex['time'] is None
pdf=Canvas('report/Reuters-AI-review.pdf' if ai_review else 'report/Reuters.pdf',pagesize=(595,842))
pdf.setTitle('Reuters 1987 | Spatio-temporal retrieval')
ink='#16383A'
orange='#B74521'
mint='#E5F1EE'
page=0

def text(x,y,s,size=11,bold=False,color=ink):
    pdf.setFillColor(HexColor(color))
    pdf.setFont('Helvetica-Bold' if bold else 'Helvetica',size)
    pdf.drawString(x,y,str(s))

def rect(x,y,w,h,color):
    pdf.setFillColor(HexColor(color))
    pdf.rect(x,y,w,h,fill=1,stroke=0)

def start(title,section):
    global y,page
    if page:
        assert y>36,(page,y)
        pdf.showPage()
    page+=1
    rect(40,801,515,4,orange)
    text(40,777,'REUTERS   /   1987                                    '+section.upper(),10,True,orange)
    text(40,733,title,24,True)
    text(40,22,'BADRI   /   BROOJ      +      IR COURSE PROJECT' + ('   /   AI REVIEW ONLY - HUMAN LABELS PENDING' if ai_review else '   /   DRAFT - HUMAN REVIEW PENDING' if pending else ''),8,True)
    text(533,22,f'{page:02}',10,True,orange)
    y=699

def para(s):
    global y
    for line in simpleSplit(s,'Helvetica',11,510):
        text(40,y,line)
        y-=15
    y-=11

def sub(s):
    global y
    text(40,y,s,14,True,orange)
    y-=23

def table(headers,rows,cols,h=21,size=10):
    global y
    for n,row in enumerate([headers]+rows):
        rect(40,y-h+6,515,h,ink if n==0 else mint if n%2 else '#F6F8F7')
        for i,(v,x) in enumerate(zip(row,cols)):
            value=str(v)
            width=(cols[i+1] if i+1<len(cols) else 555)-x-6
            font='Helvetica-Bold' if not n else 'Helvetica'
            while pdf.stringWidth(value,font,size)>width:
                value=value[:-4]+'...' if value.endswith('...') else value[:-1]+'...'
            text(x,y-h+12,value,size,n==0,'#FFFFFF' if not n else ink)
        y-=h
    y-=16

start('Searching Reuters by topic, time and place','Collection')
para('Badri and Brooj  /  Information Retrieval  /  Fall 2026-2027')
para('A search for cocoa harvest in Brazil during February 1987 brings the Bahia review from rank 11 to rank 1. The same system can answer a query with only a time and place. The study uses Reuters-21578, Distribution 1.0, for research and teaching.')
sub('From SGML to one document per NEWID')
para('The parser reads 22 files as Latin-1. It isolates REUTERS blocks, decodes HTML entities, strips control characters and collapses whitespace. A complete ID check covers 1 through 21,578. The publication timestamp remains separate from the reporting dateline and every date mentioned inside the article.')
table(['Input check','Articles','Treatment'],[
['NORM','19,043','Use the supplied title and body when available.'],
['BRIEF','1,798','Copy the title into the empty content field.'],
['UNPROC','737','Use raw text and take the first usable line as title.'],
['Missing original body','2,535','Retain every document.'],
['Missing usable dateline','2,536','Use the geographic fallback rules.'],
['Articles with authors','875','Split names and leave email null.'],
['Valid publication time','21,578','All timestamps survived parsing.']],[46,211,280])
sub('Three exceptions checked against the source')
para('NEWID 12793 contains control characters only. It retains a publication date and no embedding. NEWID 14725 has a dateline consisting of dashes, which accounts for the one-record difference between tag presence and usable values. For NEWID 17192 we assume 605:12:19 means 05:12:19 and keep 31 March.')
sub('Pipeline')
para('SGML becomes articles.jsonl. Extraction and vector encoding both read the same deduplicated title and body. The bulk loader joins by NEWID. One Elasticsearch index serves the four FastAPI endpoints and the local English web page.')

start('Dates, locations and ambiguity','Extraction')
sub('Calendar rules anchored to publication')
para('The same rule grammar parses articles and queries. Years and months retain their precision. The query analyzer expands them to inclusive intervals. Relative query dates default to 20 October 1987, the last day of this archive. Relative article dates always use the individual publication date.')
table(['Surface text','Anchor','Normalized value'],[
['early January','26 Feb 1987','1987-01-05'],
['the week ended February 22','26 Feb 1987','1987-02-16 to 1987-02-22'],
['last year','26 Feb 1987','1986'],
['last Tuesday','26 Feb 1987','1987-02-24'],
['next month','26 Feb 1987','1987-03'],
['last week of March 1987','Query','1987-03-25 to 1987-03-31']],[46,248,352])
para('Early, mid and late map to days 5, 15 and 25. Missing years inherit the anchor year. This can misread December in a January report. Fiscal years, quarters, ambiguous numbers and modal MAY remain difficult. The run returned 53,827 expressions in 15,463 articles.')
sub('Geocoding without network calls')
para('spaCy en_core_web_lg detects GPE, LOC and FAC. A country and region lexicon supplements all-capital headlines. GeoNames cities rank by population, with a fivefold preference for a country mentioned in the text. CountryInfo supplies representative national coordinates. An in-memory lookup over local data serves repeat names.')
para('Explicit entries cover Bahia, the Persian Gulf, Wall Street and other features. Salvador defaults to the Brazilian city, consistent with Bahia in article 1. El Salvador remains a separate country. Atlanta favors the default US state of Georgia. Tbilisi, Caucasus or Soviet context favors the country. Such rules can fail when both places occur.')
sub('Counting mentions')
para('Each resolved place carries a canonical name, point, country where available and separate title and body counts. Overlapping spans favor longer resolved names. The run produced 25,852 grouped records across 11,825 articles. Unresolved names are omitted.')

start('One index, two verified builds','Mapping and ingestion')
para('Elasticsearch 8.15.0 uses one primary shard, zero replicas and a strict mapping. The indexer validates every document ID and embedding norm before recreating only reuters_ir_1987. Each of two streaming_bulk runs loaded 21,578 documents in batches of 1,000 with zero failures.')
sub('Field design')
table(['Fields','Mapping and purpose'],[
['title','English text, keyword for exact lookup and autocomplete prefix field'],
['content','HTML strip, standard tokens, lowercase, stop words, length >= 3, Porter'],
['date / geopoint','Publication timestamp to seconds and a representative geo_point'],
['authors','Nested first name, last name and email as keywords'],
['temporal_expressions','Nested surface text, date value and optional inclusive end'],
['georeferences','Nested keyword with text subfield, point, country and counts'],
['content_vector','384-dimensional cosine dense_vector for 21,577 nonempty articles'],
['places / topics','Editorial keyword arrays for evaluation and filtering'],
['dateline / doc_type / source','Keywords retain provenance and explain fallback behavior']],[46,197],22,9.5)
sub('Observed _analyze output')
para('Showers continued throughout the week in <b>Bahia</b> yielded [shower, continu, throughout, week, bahia]. The title OPEC OUTPUT AND OIL PRICES yielded [opec, output, oil, price]. The title pipeline retains short tokens unless they are stop words.')
para('BAHIA COCOA REVIEW yielded [bah, bahi, bahia, coc, coco, cocoa, rev, revi, revie, review] at index time. At query time cocao stayed [cocao]. The prefix range is 3 to 15 characters.')
sub('One point per document, in priority order')
table(['Representative source','Articles','Rule'],[
['Dateline','17,997','Resolve the leading city.'],
['Body','543','Select the highest body count.'],
['PLACES','952','Use the first country center.'],
['Missing','2,086','Leave the field absent and give no spatial bonus.']],[46,203,280])

start('How a query becomes a score','Retrieval')
sub('Title suggestions')
para('GET /autocomplete uses an AND match on title.autocomplete with AUTO fuzziness, plus an exact boost. It supports terms anywhere in the title. Over-fetching allows duplicate removal. Exact prefixes and shorter headlines take precedence in the candidate list.')
table(['Typed','Count','First suggestion'],[
['co',0,'No suggestions before three characters'],
['coc',10,'BAHIA COCOA REVIEW'],['cocao',10,'BAHIA COCOA REVIEW'],
['opec oil',10,'IRAQ REJECTS NEW OPEC OIL QUOTA']],[46,135,210])
sub('GET /search  |  fixed profile D')
para('Score = BM25 + 9(1 + cosine) + 10 exp(-0.5 (days / 14)^2) + 8 exp(-0.5 (km / 1000)^2). The Painless script skips absent signals. The cosine offset keeps scores nonnegative. Missing content vectors and missing points receive zero for the respective term.')
para('BM25 uses multi_match on title^3 and content. Both queries and articles use all-MiniLM-L6-v2 with a quantized ONNX encoder, a 256-token limit, attention-mask pooling and L2 normalization. Long stories can lose context beyond the token limit.')
para('Time distance is measured from the midpoint of the requested interval to publication. Spatial distance uses the great-circle arc between representative points. A and C require a lexical match for text queries. B and D score all documents to allow semantic-only hits. Blank text removes lexical and semantic signals. A and B then tie at zero in single-shard _doc order.')
sub('Training before evaluation')
para('Three training tuples used coffee in London in March, yen dollar in Tokyo in April and wheat in Chicago in June. The proxy averages top-ten title word coverage multiplied by (1 + month match + 500 km Gaussian proximity) / 3. It favors literal headlines. These are tuning scores, separate from human judgments.')
table(['BM25 / cosine / time / place','Days','Kilometers','Mean proxy'],[['1 / 2 / 2 / 2',7,500,'0.589'],['1 / 6 / 6 / 5',10,700,'0.756'],['1 / 9 / 10 / 8',14,1000,'0.824']],[46,250,325,445])
start('Where and when the news appeared','Analytics')
para('GET /top-places uses nested terms on georeferences.text, reverse_nested document counts and a geo-centroid for each map marker. The local SVG map uses CountryInfo outlines. Country labels describe subjects, while the extractor sees names mentioned anywhere in the text.')
table(['Place','Distinct articles','Reuters country labels'],[[p['name'],p['count'],p['label_count'] if p['label_count'] is not None else 'City - no country comparison'] for p in services['geo']['places']],[46,215,350],18)
para('The original labels include repeats. The 12,542 USA entries occur in 12,541 documents, 1,489 UK entries in 1,485 and 1,138 Japan entries in 1,136. German counts combine East and West labels. Many US domestic articles leave the nation implicit. Japan also appears in stories labeled for other countries.')
sub('GET /docs-over-time  |  26 February to 20 October')
para('A daily date_histogram with extended bounds retains all 237 days. Only 58 contain articles. All 21,578 documents are counted once. The text query crude oil matches 1,587 articles, 15 within 500 km of the Persian Gulf point and 9 there in March. These are reporting locations, which can differ from event locations.')
buckets=services['charts'][0]['buckets']
peak=max(b['count'] for b in buckets)
text(40,y,'ARTICLES PER DAY     /     PEAK '+str(peak),9,True,orange)
y-=128
for i,b in enumerate(buckets):
    rect(40+i*2.16,y,1.9,112*b['count']/peak,ink)
    if b['date'].endswith('-01'):
        text(40+i*2.16,y-14,b['date'][5:7],9)
y-=40
para('May, July, August and September have no publication dates. The empty bars reflect gaps in the collection.')

for pair in [(1,2),(3,4),(5,)]:
    start('Top ten results  /  '+ ' and '.join('Q'+str(i) for i in pair),'Frozen run D')
    for q in pair:
        sub('Q'+str(q)+'     '+'   /   '.join(v or '-' for v in queries[q-1]))
        ids=runs[str(q)]['D'][:10]
        table(['Rank','NEWID','Date','Headline'],[[k,i,docs[i]['date'][:10],docs[i]['title']] for k,i in enumerate(ids,1)],[46,81,130,196],20,8.5)
        para({1:'NEWID 1 moved from 11 in A to 2 in C and 1 in D. Its February publication and Salvador location helped it overtake the April grain story 15106. The Brazil center remains far from Bahia.',
              2:'The first two results have the same headline and different IDs. Their Brussels dateline shows how strong OPEC wording can outweigh a distant location.',
              3:'Tokyo provides the only non-text signal. The first result stays at the top while the second changes from 3493 in A to 7538 in D.',
              4:'April adds a recency preference. The first two hits remain in the same order as A. The time expression is a soft preference in search and a hard filter in the histogram.',
              5:'The top article is dated 15 June in London. No topic was specified, so a confectionery tax story can rank first. The first 10 of A and D have no common IDs.'}[q])
    if pair==(5,):
        sub('Additional evaluation tuples')
        table(['Q','Keywords','Time','Place'],[[n,*[s or '-' for s in row]] for n,row in enumerate(queries[5:],6)],[46,86,262,406],19,9.5)
        para('These ten tuples add currencies, companies, commodities and another text-free case. None uses a publication month missing from the collection.')

start('What the measurements support','Evaluation')
sub('Countries  /  500 randomly sampled articles')
para('Seed 21578 fixes a simple random sample without replacement, including 56 empty label sets. For each article, distinct extracted country codes are compared with distinct editorial country codes. Neither datelines nor PLACES fallback points enter the predictions. Unknown cross-border countries contribute no prediction.')
table(['Matches','Predicted','Labeled','Precision','Recall','F1'],[[328,498,560,'65.86%','58.57%','62.00%']],[46,125,213,300,392,478])
para('This micro-average weights common countries heavily. US dominance and incomplete editorial coverage limit the interpretation. East and West Germany map to DE and the USSR to RU. Mapping former states to a single successor loses historical detail.')
sub('Dates  /  50 articles with AI annotations' if ai_review else 'Dates  /  50 separate articles')
t=ex['time']
para(('The independent worksheet is awaiting human annotation. No temporal detection or normalization accuracy is claimed.' if t is None else f"Reference occurrences {t['gold']}. Predicted {t['predicted']}. Detected {t['detected']}. Correctly normalized {t['normalized']}.")+' Surface matches use exact occurrence counts per article. Correct normalization additionally requires matching interval bounds.')
sub('Retrieval  /  15 queries and four variants')
if ai_review:
    para('Codex graded 495 distinct query and article pairs using headlines, dates, locations and selected body passages. Grade 2 requires all requested components. Grade 1 indicates a partial match and 0 an irrelevant result. Human review remains pending.')
else:
    para('The 60 runs supplied 1,200 ranks. Deduplication by query and NEWID left 495 pairs, split into 248 for Badri and 247 for Brooj. Reviewers see article text and the query without rank or system identity. Grades 0, 1 and 2 mean irrelevant, partly relevant and fully relevant.')
table(['System','Signals','P@10','MAP','nDCG@10'],[[v,s,*([f'{n:.3f}' for n in metrics[v]['mean']] if metrics else ['Pending']*3)] for v,s in zip('ABCD',['BM25','BM25 + cosine','BM25 + time + place','All four'])],[46,126,315,389,465])
para('P@10 and AP treat grades 1 and 2 as relevant. AP sums precision at relevant ranks in the 20 returned results and divides by the total positives in the pool. MAP averages 15 AP scores. nDCG uses (2^grade - 1) / log2(rank + 1) with an ideal top ten from the pool. Zero-positive queries score zero.')
if ai_review:
    para('D leads A on nDCG@10 for 13 queries and ties on two. For Q5, London and 15 June break a lexical tie. Q2 and Q12 reach 1.0 even though their pools contain no grade 2 result. Their best available matches are partial.')
elif metrics:
    para('D minus A for precision, MAP and nDCG respectively   '+', '.join(f'{d-a:+.3f}' for d,a in zip(metrics['D']['mean'],metrics['A']['mean'])))
else:
    para('Ranking movement alone cannot establish whether D improves relevance. The comparison remains open until the team completes the worksheets.')

start('Three failures in the ranked output','Error analysis')
para('These are direct inspections of the first ranked articles. Each shows a mismatch to a requested component. The top result can miss a requested condition even when the overall ranking improves.')
sub('Q2   /   Oil prices near the Persian Gulf')
para('NEWID 6208 discusses the OPEC price target but was filed from Brussels on 17 March. Q2 asks for 25-31 March near the Persian Gulf. High lexical similarity and a broad time kernel leave the article first. ID 6177 repeats the headline, reducing variety. The reporting city also differs from the region under discussion.')
sub('Q6   /   A US deficit query retrieves India')
para('NEWID 6964 reports the Indian trade deficit from New Delhi on 19 March. It ranks first in both A and D. The month matches, and the headline contains both requested terms. US country-center distance removes the spatial bonus, but it does not penalize a wrong location beyond that lost bonus.')
sub('Q11   /   Sugar production in Brazil')
para('NEWID 3639 reports Thai production from London on 11 March. The request specifies Brazil in June. The phrase sugar production is an exact headline match and strong enough to win despite both missing preferences. The reporting city, event country and query country are three different places.')
sub('Movement between A and D')
table(['Query','First A','First D','Shared IDs in first ten'],[[q,runs[q]['A'][0],runs[q]['D'][0],len(set(runs[q]['A'][:10])&set(runs[q]['D'][:10]))] for q in ['1','2','5','6','10','11']],[46,155,255,375],19)
para('Extraction also affects downstream results. NEWID 915 uses Saudi as an adjective and has no extracted country. NEWID 9574 explicitly says U.S. but has no editorial place. One case lowers recall and the other lowers measured precision.')

start('Reproduction and attribution','Project record')
sub('Reproduction')
para('Use the README commands in a clean Python 3.12 environment. Place the 22 SGML files in data/raw. Generate the parsed articles, extractions and vectors. Start the local Elasticsearch backend, run the validated bulk loader and verify index counts. Launch Uvicorn and exercise the service tests. The frozen run IDs and queries are stored in eval/.')
sub('Team responsibilities and verified work')
para('Brooj (A) supplied the baseline archive containing the parser, Docker configuration, mapping, index scripts, autocomplete, daily aggregation, initial API and charts. The task sheet assigns A the service layer, final indexing and metric calculations.')
para('Badri (B) is assigned the extraction experiments, time and place processing, embeddings, ranked variants, evaluation of extraction and error analysis. The implementation in this working copy was developed with Codex assistance. The worksheet assigns query design, judgments, report, slides and demo to both members. Assignment does not establish individual authorship.')
sub('AI disclosure')
para('OpenAI Codex assisted with reviewing the archive, writing and testing code, local execution, drafting additional queries, inspecting results, and preparing this report and slides. ' + ('This review uses AI labels for dates and relevance. The team has yet to supply independent human judgments.' if ai_review else 'AI output is excluded from the human gold labels.') + ' Both members must explain the implementation.')
sub('Sources and software')
para('H. Abdelhaq, Smart Spatio-Temporal Document Retrieval, IR course handout, 29 November 2026. D. D. Lewis, Reuters-21578, Distribution 1.0, README v1.2, 1997. Copyright Reuters Ltd. Research and teaching use only.')
para('Elastic, Elasticsearch 8.15 and elasticsearch-py. Explosion, spaCy 3.8 and en_core_web_lg 3.8. GeoNames via geonamescache 3.0.2 and CountryInfo 1.1.0 for centers and map outlines. Supplementary feature coordinates are approximate project constants.')
para('Sentence Transformers, all-MiniLM-L6-v2, Hugging Face ONNX AVX2 model. ONNX Runtime, Tokenizers, NumPy and python-dateutil. FastAPI and Uvicorn. OpenPyXL, Matplotlib, ReportLab and python-pptx. See requirements.txt for versions.')
if ai_review:
    start('How the rankings compare by query','AI evaluation')
    sub('nDCG@10 across the four variants')
    table(['Query','Topic or location','A','B','C','D','D minus A'],
          [[q, queries[int(q)-1][0] or queries[int(q)-1][2], *[f"{metrics[v]['queries'][q][2]:.3f}" for v in 'ABCD'],
          f"{metrics['D']['queries'][q][2]-metrics['A']['queries'][q][2]:+.3f}"] for q in runs],
          [46,98,239,300,360,421,476],19)
    sub('Interpreting the differences')
    para('For Q5, D promotes reports filed from London on 15 June. Without text, A uses internal document order. For Q15, all twenty of the A results match the month, so they earn partial credit. D also matches Paris. These two queries contribute disproportionately to the average improvement.')
    para('Q8 gains little because many New York merger headlines concern companies outside banking. A geographic bonus cannot identify a bank. Grade 1 and grade 2 both count toward precision, so precision alone conceals this distinction.')
    sub('Temporal errors and limitations')
    para('In article 8242 the signing is still ahead. The weekday rule picks the preceding Thursday. In 7317, April Six uses a written number and the extractor returns only the month. Article 10297 repeats several dates, so it has an outsized effect on occurrence counts.')
    para('The AI reviewer had seen some earlier results. These figures support debugging. Independent human annotations and relevance grades are still needed for the course evaluation.')
assert y>36,y
pdf.save()
print('Report pages',page)
if ai_review:
    sys.exit(0)


deck=Presentation()
deck.slide_width=Inches(13.33)
deck.slide_height=Inches(7.5)

def color(c):
    return RGBColor.from_string(c.lstrip('#'))

def box(x,y,w,h,fill):
    shape=slide.shapes.add_shape(1,Inches(x),Inches(y),Inches(w),Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb=color(fill)
    shape.line.fill.background()

def label(x,y,w,h,s,size=20,c=ink,bold=False):
    shape=slide.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h))
    f=shape.text_frame
    f.word_wrap=True
    f.auto_size=None
    f.margin_top=f.margin_bottom=f.margin_left=f.margin_right=0
    p=f.paragraphs[0]
    p.text=str(s)
    p.font.name='Calibri'
    p.font.size=Pt(size)
    p.font.bold=bold
    p.font.color.rgb=color(c)

def new(title,tag,notes):
    global slide
    slide=deck.slides.add_slide(deck.slide_layouts[6])
    box(0,0,13.33,7.5,'#F8F8F4')
    box(.62,.36,12.05,.055,orange)
    label(.65,.56,11,.35,'REUTERS    /    1987      +      '+tag.upper(),13,orange,True)
    label(.62,1.02,12.1,.98,title,34,ink,True)
    label(.65,7,11,.28,'BADRI   /   BROOJ      +      INFORMATION RETRIEVAL'+('      /      REVIEW DRAFT' if pending else ''),12,ink,True)
    label(12,6.95,.7,.35,f'{len(deck.slides):02}',15,orange,True)
    slide.notes_slide.notes_text_frame.text=notes

def lines(rows):
    for k,(topic,detail) in enumerate(rows):
        y=2.13+k*1.09
        box(.65,y,.06,.82,orange)
        label(.88,y+.02,3.15,.8,topic,21,ink,True)
        label(4.1,y+.02,8.48,1,detail,19)

def bars(rows,maximum):
    for i,(name,val) in enumerate(rows):
        y=2.15+.75*i
        label(.7,y,2.9,.52,name,18,ink,True)
        box(3.5,y+.05,7.4,.28,mint)
        box(3.5,y+.05,7.4*val/maximum,.28,orange if i==0 else ink)
        label(11.2,y-.06,1.4,.55,f'{val:,}',19,ink,True)

new('Searching news by topic, time and place','Reuters-21578, Distribution 1.0','0:00-0:45 | Brooj. Introduce Reuters and ask which cocoa story best fits Brazil in February. Preview the live demo.')
label(.7,2.22,11.8,.88,'“cocoa harvest”',42,orange,True)
label(.7,3.28,11.5,.73,'February 1987    /    Brazil',30)
box(.7,4.6,11.8,1.3,ink)
label(1,4.91,11.2,.77,'21,578 articles     ·     22 SGML files     ·     1 search index',24,'#FFFFFF',True)
new('Every NEWID survives the import','Parsing and indexing','0:45-1:35 | Brooj. Explain latin-1, control characters, the empty article and strict mapping. Show the two successful bulk logs.')
lines([('19,043 normal','Parse the supplied headline, byline, dateline and body.'),
       ('1,798 briefs','Copy the title into content. Encode the text once.'),
       ('737 unprocessed','Use the first usable line as title. Keep empty ID 12793 without a vector.'),
       ('Two bulk runs','Each loaded 21,578 articles with zero failures. Both passed field coverage checks.')])
new('The article date anchors the calendar','Extraction','1:35-2:25 | Badri. Explain the difference between publication date, reporting city and dates mentioned in a story.')
lines([('26 February 1987','Publication date for the Bahia cocoa review, NEWID 1.'),
       ('Early January','The rule uses 5 January 1987 as an approximate day.'),
       ('Week ended Feb 22','Inclusive range from 16 to 22 February 1987.'),
       ('Salvador','Bahia supports the Brazilian city. Editorial labels stay out of the predictions.')])
new('Where does each article belong?','Representative point','2:25-3:10 | Badri. Explain spaCy GPE, LOC and FAC, local city lookup, context and the fallback order.')
bars([('Dateline city',17997),('Body frequency',543),('First country',952),('No location',2086)],18000)
label(.72,5.63,11.5,.82,'19,492 articles have a representative point. Missing locations receive no distance bonus.',22,ink,True)
new('Four signals contribute to the final rank','Search','3:10-4:10 | Badri. Show how three held-out training topics selected weights. Discuss the 256-token limit and the offset for cosine.')
lines([('BM25  ×  1','Give title terms three times the weight of body terms.'),
       ('Cosine  ×  9','Compare normalized 384-dimensional MiniLM vectors. Shift similarity by one.'),
       ('Time  ×  10','Gaussian proximity to the interval midpoint with a 14-day scale.'),
       ('Place  ×  8','Gaussian proximity to query coordinates with a 1,000 km scale.')])
new('The Bahia review moves from 11 to 1','Q1 ranking','4:10-5:00 | Badri. Compare A with C to isolate the geographic and temporal contribution. Explain why a soybean story can still appear.')
for i,(v,s,rank) in enumerate([('A','BM25',11),('B','+ meaning',4),('C','+ time and place',2),('D','All four',1)]):
    x=.7+i*3
    box(x,2.2,2.78,2.95,ink if i==3 else mint)
    label(x+.2,2.46,2.28,.5,v,21,orange if i<3 else '#FFFFFF',True)
    label(x+.2,3,2.34,.95,'#'+str(rank),43,ink if i<3 else '#FFFFFF',True)
    label(x+.2,4.28,2.5,.65,s,17,ink if i<3 else '#FFFFFF')
label(.72,5.65,11.7,.8,'BAHIA COCOA REVIEW     /     Salvador     /     26 February 1987',22,ink,True)
new('The United States leads the mention counts','Top locations','5:00-5:45 | Brooj. Compare with 12,541 documents carrying the USA label. Explain reverse_nested and why labels differ.')
bars([(p['name'],p['count']) for p in services['geo']['places'][:5]],4646)
label(.73,6.06,11.9,.68,'Each article counts once per place, even when the name repeats.',20,ink,True)
new('Evaluation separates labels from predictions','Evaluation','5:45-6:45 | Badri. Explain the difference between missing place labels and missing predictions. Show the blind pool and completed measurements when available.')
lines([('500 articles','Country precision 65.86%, recall 58.57% and F1 62.00% against editorial labels.'),
       ('50 articles','Human temporal annotation pending.' if not t else f"Detected {t['detected']} of {t['gold']}. Correctly normalized {t['normalized']}."),
       ('495 pairs','15 queries, 4 variants, 20 results each. Remove duplicate IDs within each query.'),
       ('Human grades','P@10, MAP and nDCG@10 await complete 0-2 judgments.' if not metrics else 'D scores   '+', '.join(f'{v:.3f}' for v in metrics['D']['mean']))])
new('Strong headline matches can outweigh distance','Error analysis','6:45-7:40 | Badri. The signals are soft preferences. Distinguish observable mismatches from human relevance scores.')
lines([('Q2  /  OPEC','The first story was filed from Brussels on March 17, outside the requested week and region.'),
       ('Q6  /  US trade','An Indian deficit story matches the headline terms and month. It still leads D.'),
       ('Q11  /  Brazil','A London report on Thai sugar in March leads a June query about Brazil.'),
       ('Interpretation','The reporting city can be far from the event. Missing a bonus does not exclude an article.')])
new('Live demo  /  Three views of the same index','127.0.0.1:8000','7:40-10:00 | Brooj runs the page. Badri explains the Q5 tie and Gulf filter. Close with team responsibilities and AI disclosure.')
lines([('Search','Type co, coc and cocao. Run cocoa harvest with February 1987 and Brazil.'),
       ('No keywords','Enter 15 June 1987 and London. Inspect the publication date of ID 18395.'),
       ('Top 10 places','Compare the mapped counts with the Reuters country labels.'),
       ('Documents over time','Clear the filters. Then enter crude oil and Persian Gulf. The count falls to 15.')])
label(.7,6.61,11.9,.29,'Reuters-21578, Distribution 1.0   /   Elastic · spaCy · GeoNames · MiniLM   /   Code and drafts assisted by Codex',12)
deck.save('report/Reuters.pptx')
print('Slides',len(deck.slides))
