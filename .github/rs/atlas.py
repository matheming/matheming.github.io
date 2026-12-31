"""Metadata sources and deterministic atlas merge. Python 3.10+, stdlib."""
import datetime
import hashlib
import html
import json
import re
import subprocess
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlencode, urlsplit, quote

ROOT = Path(__file__).resolve().parents[2] / 'ranking-and-selection'
PAGE = ROOT / 'index.html'
TODAY = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date()
DB_PATTERN = re.compile(r'^const DB=(\[.*\]);$', re.M)
ZH = r'排序[与和]?选[择优]|(?:最优|最优的|最佳)?计算量分配|(?:仿真|计算|计量)预算分配|仿真选优'
EN = r'ranking[- &]+(?:and[- ]+)?selection|optimal comput(?:ing|ational) budget allocation|\bOCBA\b|indifference[- ]zone|selection of the best|best (?:simulated )?system selection|simulation budget allocation|ranking and selecting'
RELEVANT = re.compile(EN+'|'+ZH,re.I)
QUERIES = ['ranking and selection','optimal computing budget allocation','排序选优','排序与选择','最优计算量分配','仿真预算分配']
def records(s):
    return json.loads(DB_PATTERN.search(s)[1])


def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKD', s.casefold()) if c.isalnum())


def names(p):
    return {norm(p[k]) for k in ('t','at','en') if p.get(k)}


def doi(s):
    return re.sub('^https?://(dx[.])?doi[.]org/', '', (s or '').strip().lower())


def get(url, **params):
    target = url + ('?' + urlencode(params,quote_via=quote) if params else '')
    return subprocess.check_output(['curl','-fsSL','--proto','=https','--connect-timeout','8','--max-time','24','--max-filesize','25000000',
                                    '--retry','2','--retry-all-errors','--retry-delay','4','--retry-max-time','30',target])


def abstract_text(index):
    if not index:return ''
    return ' '.join(w for _,w in sorted((i,w) for w,positions in index.items() for i in positions))


def get_oa(x):
    return dict(id=x['id'].split('/')[-1], t=x['title'], y=x['publication_year'],
                a=[z['author']['display_name'] for z in x['authorships']],
                j=((x['primary_location'] or {}).get('source') or {}).get('display_name',''),
                d=doi(x['doi']), oa=x['cited_by_count'],summary=abstract_text(x.get('abstract_inverted_index')),
                r=[r.split('/')[-1] for r in x['referenced_works']], kind=x['type'])


def scan():
    start=(TODAY-datetime.timedelta(days=180)).isoformat()
    found=[]
    errors={}
    counts={}
    def collect(source, search):
        try:
            n=len(found)
            for p in search():
                if p.get('t') and RELEVANT.search(p['t']+' '+p.get('summary','')):
                    found.append(dict(source=source,**p))
            counts[source]=len(found)-n
            print(source,len(found)-n)
        except Exception as e:
            errors[source]=str(e)
            print(source,'FAILED',e)
    def arxiv():
        query='ti:"ranking and selection" OR abs:"ranking and selection" OR abs:"ranking & selection" OR abs:"optimal computing budget allocation" OR abs:OCBA OR ti:"indifference zone" OR ti:"simulation budget allocation"'
        raw=get('https://export.arxiv.org/api/query',search_query=query,sortBy='submittedDate',
                sortOrder='descending',max_results=100)
        entries=ET.fromstring(raw).findall('{*}entry')
        if not entries: raise ValueError('empty arXiv response')
        for x in entries:
            ax=re.sub(r'v\d+$','',x.findtext('{*}id').split('/')[-1])
            if not re.fullmatch(r'\d{4}\.\d{4,5}',ax):raise ValueError('unexpected arXiv entry')
            year=int(x.findtext('{*}published')[:4])
            yield dict(ax=ax,ay=year,t=' '.join(x.findtext('{*}title').split()),y=year,
                       j='arXiv',pre=1,d='10.48550/arxiv.'+ax,
                       a=[a.findtext('{*}name') for a in x.findall('{*}author')],
                       published_doi=x.findtext('{*}doi'),summary=x.findtext('{*}summary',''))
    def crossref(query):
        raw=get('https://api.crossref.org/works',**{'query.title':query,
            'filter':'from-pub-date:'+start+',until-pub-date:'+str(TODAY),'rows':150})
        items=json.loads(raw)['message']['items']
        if not items and query==QUERIES[0]: raise ValueError('empty Crossref response')
        for x in items:
            if not x.get('title'):continue
            yield dict(t=html.unescape(re.sub('<[^>]*>','',x['title'][0])),d=doi(x['DOI']),
                       a=[' '.join([a.get('given',''),a.get('family',a.get('name',''))]).strip() for a in x.get('author',[])],
                       y=(x.get('published-print') or x['published'])['date-parts'][0][0],
                       summary=re.sub('<[^>]+>',' ',x.get('abstract','')),j=(x.get('container-title') or [''])[0],v=x.get('volume',''),p=x.get('page',''),
                       issue=x.get('issue',''),kind=x.get('type'))
    def openalex(query):
        raw=get('https://api.openalex.org/works',filter='title.search:"'+query+'",from_publication_date:'+start+',to_publication_date:'+str(TODAY),
                sort='publication_date:desc',per_page=200,select='id,title,publication_year,authorships,primary_location,doi,cited_by_count,referenced_works,type,abstract_inverted_index')
        items=json.loads(raw)['results']
        if not items and query==QUERIES[0]: raise ValueError('empty OpenAlex response')
        for x in items:
            yield get_oa(x)
    collect('arXiv',arxiv)
    for query in QUERIES:
        collect('Crossref '+query,lambda:crossref(query))
        collect('OpenAlex '+query,lambda:openalex(query))
    return found,counts,errors


def validate(db):
    for key in ('id','d','ax','oaId'):
        ids=[p[key].lower() for p in db if p.get(key)]
        if len(set(ids))!=len(ids):raise ValueError('duplicate '+key)
    ids={p['id'] for p in db}
    if any(p.get('oaId') in ids-{p['id']} for p in db):raise ValueError('conflicting OpenAlex ID')
    for p in db:
        if not (p['t'] and p['j'] and p['a'] and all(isinstance(a,str) and a.strip() for a in p['a'])
                and 1800<=p['y']<=TODAY.year+1 and p['g'] in range(7)
                and re.fullmatch('[a-zA-Z0-9_-]+',p['id'])
                and (p.get('wf') or p.get('d') or p.get('ax') or p.get('url') or re.fullmatch(r'W[0-9]+',p['id']))):
            raise ValueError('invalid metadata '+p['id'])
        if len(set(p['r']))!=len(p['r']) or not set(p['r'])<=ids-{p['id']}:
            raise ValueError('invalid references '+p['id'])
        if p.get('ax') and not (re.fullmatch(r'[a-zA-Z0-9./-]+',p['ax']) and isinstance(p['ay'],int)):
            raise ValueError('invalid arXiv '+p['id'])
        if p.get('oaId') and not re.fullmatch('W[0-9]+',p['oaId']):raise ValueError('invalid OpenAlex ID')
        if p.get('url') and urlsplit(p['url']).scheme not in ('http','https'):raise ValueError('invalid source URL')
        if p.get('wf'):
            u=urlsplit(p['wf'])
            if u.scheme!='https' or u.netloc!='d.wanfangdata.com.cn': raise ValueError('unexpected source URL')
    print(len(db),'records,',sum(len(p['r']) for p in db),'links,',
          sum(bool(p.get('cn')) for p in db),'Chinese,',sum(bool(p.get('ax')) for p in db),'arXiv')


def merge(db,batch):
    byid={p['id']:p for p in db}
    added=[]
    for item in batch:
        p=item.copy()
        match=p.pop('match',None)
        if set(p)-set('id t y a j d g v p issue r oa oaId cn wf ax ay pre at en ea ej conf chapter adj mf'.split()):
            raise ValueError('use reviewed atlas fields only')
        if p.get('d'): p['d']=doi(p['d'])
        if match:
            old=byid[match]
            if p.get('id',match)!=match:raise ValueError('preserve the original ID')
            if p.get('ax') and old.get('ax') and p['ax']!=old['ax']:raise ValueError('conflicting arXiv IDs')
            if old.get('pre') and p.get('j') and p['j']!='arXiv':
                if not p.get('d') or not p.get('y') or 'oa' not in p: raise ValueError('verify journal version first')
                old.pop('pre')
                old.pop('url',None)
                old['oaId']=p.get('oaId','')
                if old['t']!=p.get('t',old['t']):old['at']=old['t']
            elif p.get('d') and old['d'] and p['d']!=doi(old['d']):
                raise ValueError('conflicting DOIs')
            refs=p.pop('r',[])
            old.update(p)
            old['r']=list(dict.fromkeys(old['r']+refs))
        else:
            if any(names(p)&names(x) for x in db):
                raise ValueError('possible existing version: '+p['t'])
            if not p.get('id'):
                p['id']=('CN' if p.get('cn') else 'RS')+hashlib.sha256((p.get('d') or p['wf']).encode()).hexdigest()[:14]
            if p['id'] in byid:raise ValueError('duplicate id')
            new=dict({'r':[],'oa':None,'d':'','v':'','p':''},**p)
            db.append(new)
            byid[new['id']]=new
            added.append(new)
    if added:
        for p in db:p.pop('new',None)
        for p in added:p['new']=1
    validate(db)
