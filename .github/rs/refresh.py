"""Unattended screening. Network responses never supply HTML, code or shell arguments."""
import copy
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote
from classifier import Classifier
from atlas import PAGE, TODAY, DB_PATTERN, get, get_oa, doi, merge, names, norm, records, scan, validate, QUERIES, RELEVANT

DOI = re.compile(r'10\.\d{4,9}/[-._;()/:a-z0-9+]+',re.I)
AX = re.compile(r'\d{4}\.\d{4,5}')
BAD = re.compile(r'replication package|corrigendum|erratum|retract|supplementary|withdrawn|addendum|feature ranking and selection|embryo|biosignal|gene ranking|web page ranking|基因排序|特征排序',re.I)
MAIN = RELEVANT
STRONG = re.compile(r'optimal comput(?:ing|ational) budget allocation|indifference[- ]zone|(?:fixed[- ](?:precision|budget)|simulation|sequential|Bayesian|multi[- ]objective|large[- ]scale) ranking[- &]+(?:and[- ]+)?selection|probability of correct selection|仿真排序选优|最优计算量分配|正确选择概率|仿真预算分配',re.I)
METHOD = re.compile(r'OCBA|simulat(?:ed systems|ion replications|ion optimization|ion budget)|simulation[- ]based|selection of the best|best (?:simulated )?system|correct (?:ranking|selection)|opportunity cost|indifference.zone|knowledge gradient|budget allocation|multiple comparisons with the best|序贯选择|排序选优|仿真优化|仿真预算|计量预算分配|仿真复制',re.I)
MF = re.compile('multi[- ]?fidelity|多保真',re.I)
TOPICS = [(5,'covariate|contextual|multi[- ]?fidelity|协变量|多保真'),(4,'constrain|subset|multi[- ]?objective|feasib|screening|约束|子集|多目标'),(3,'large[- ]scale|parallel|many alternatives|大规模|并行'),(2,'bayes|knowledge.gradient|posterior|贝叶斯|知识梯度'),(1,'budget|allocation|OCBA|large deviations|预算|分配')]


def topic(t):
    return next((i for i,rx in TOPICS if re.search(rx,t,re.I)),0)


def safe(p):
    for v in [p.get(k,'') for k in ('t','j','v','issue','p','en','at')]+p.get('a',[]):
        if not isinstance(v,str) or len(v)>700 or re.search(r'[<>\x00-\x1f]|^\s*[=+@-]',v):return False
    if not (p.get('t') and p.get('j') and p.get('a') and all(p['a']) and 1900<=p.get('y',0)<=TODAY.year):
        return False
    if p.get('ax') and not AX.fullmatch(p['ax']):return False
    if p.get('d') and not DOI.fullmatch(p['d']):return False
    if p.get('cn') and p['cn'] not in {'期刊','硕士','博士'}:return False
    if p.get('wf') and not re.fullmatch(r'https://d\.wanfangdata\.com\.cn/(?:periodical|thesis)/[A-Za-z0-9%_+=.-]+',p['wf']):return False
    return bool(p.get('wf') or p.get('d'))


def screen(p):
    if not safe(p) or p.get('truncated'):return False
    t=p['t']
    abstract=p.get('summary','')
    source=p['source']
    if BAD.search(t):return False
    if source not in ('Wanfang','arXiv') and p.get('kind') not in ('article','journal-article','proceedings-article','conference-paper'):
        return False
    if source!='arXiv' and p.get('d','').startswith(('10.48550/','10.5281/','10.6084/','10.2139/')):return False
    if source=='arXiv' and re.search('withdrawn',abstract,re.I):return False
    return bool(STRONG.search(t) or (MAIN.search(t) and METHOD.search(t+' '+abstract))
                or (STRONG.search(abstract) and re.search(r'we (?:then )?(?:propose|develop|introduce|apply|adapt)|提出|采用|应用',abstract,re.I)))


def same_authors(x,y):
    def surnames(p):
        return {norm(n.split()[-1]) for n in p['a'] if n.strip()}
    return len(x['a'])==len(y['a']) and surnames(x)==surnames(y)


def enrich(p):
    # Read-only lookups by verified DOI. Missing citation counts stay unknown.
    if p.get('id') or not p.get('d'):return
    try:
        x=get_oa(json.loads(get('https://api.openalex.org/works/https://doi.org/'+quote(p['d'],safe='/'))))
        if doi(x['d'])==p['d'] and names(x)&names(p):
            p.update({k:x[k] for k in ('id','r','oa')})
    except Exception:
        print('Citation metadata unavailable for one item')
    time.sleep(.4)


def assess(p,ai,decisions):
    # Preclude unsupported records and use deterministic criteria independently of the model.
    if p.get('truncated') or (p['source'] not in ('arXiv','Wanfang') and
            p.get('kind') not in ('journal-article','article','proceedings-article','conference-paper')):return False
    if p['source']!='arXiv' and p.get('d','').startswith(('10.48550/','10.5281/','10.6084/','10.2139/')):return False
    rule=screen(p)
    if not rule and (BAD.search(p['t']) or not MAIN.search(p['t'])):
        return False
    result=ai.classify(p)
    yes=result['label'] in ('method','application')
    # A bare mention in a title does not establish the method.
    evidence=result.get('evidence','')
    specific=bool(STRONG.search(evidence) or METHOD.search(evidence))
    enough=specific and (result.get('field')=='abstract' or bool(STRONG.search(p['t'])))
    accept=rule and yes and enough
    decision='include' if accept else 'exclude' if not rule and result['label']=='other' else 'review'
    decisions.append({**{k:p[k] for k in ('source','t','d','ax','wf') if p.get(k)},
                      **result,'rule':rule,'action':decision})
    return accept


def decide(db,found,online=True,*,ai,decisions):
    pending=[]
    changes=[]
    # Reuse the longest available abstract when two indexes agree on both DOI and title.
    abstracts={}
    for p in found:
        if p.get('d') and p.get('summary'):
            k=(doi(p['d']),norm(p['t']))
            abstracts[k]=max(abstracts.get(k,''),p['summary'],key=len)
    for p in sorted(found,key=lambda x:(x['source']=='arXiv',not screen(x),-int(x.get('y') or 0))):
        if p.get('d') and (doi(p['d']),norm(p['t'])) in abstracts:
            p['summary']=abstracts[doi(p['d']),norm(p['t'])]
        key=doi(p.get('d'))
        ax=p.get('ax')
        if key and any(doi(q['d'])==key for q in db):continue
        if ax and any(q.get('ax')==ax for q in db):continue
        if not safe(p) or BAD.search(p['t']):
            pending.append(p)
            continue
        matches=[q for q in db if names(p)&names(q)]
        if matches and len(matches)==1 and same_authors(matches[0],p):
            old=matches[0]
            if ax and not old.get('ax') and not old.get('cn') and not old.get('pre') and (not p.get('published_doi') or doi(p['published_doi'])==doi(old['d'])):
                changes.append(dict(match=old['id'],ax=ax,ay=p['ay'],at=p['t']))
                merge(db,changes[-1:])
                continue
            if old.get('pre') and not old.get('cn') and p.get('kind') in ('journal-article','article','conference-paper','proceedings-article') and not key.startswith('10.48550/') and not BAD.search(p['t']) and key:
                if online:enrich(p)
                if p.get('id') and any(q!=old and p['id'] in (q['id'],q.get('oaId')) for q in db):
                    pending.append(p)
                    continue
                changes.append(dict(match=old['id'],j=p['j'],d=key,y=p['y'],oa=p.get('oa'),
                                    conf=int(p['kind'] in ('proceedings-article','conference-paper')),oaId=p.get('id',''),v=p.get('v',''),p=p.get('p',''),issue=p.get('issue','')))
                merge(db,changes[-1:])
                continue
        if matches or p.get('published_doi') or not assess(p,ai,decisions):
            pending.append(p)
            continue
        if online:enrich(p)
        if p.get('id') and any(p['id'] in (q['id'],q.get('oaId')) for q in db):
            pending.append(p)
            continue
        row={k:p[k] for k in ('id','t','a','j','y','wf','d','oa','ax','ay','pre','cn','v','issue','p') if p.get(k) or p.get(k)==0}
        if key:row['d']=key
        if p.get('kind') in ('proceedings-article','conference-paper'):row['conf']=1
        if not row.get('conf') and not row.get('cn') and re.search('[一-龥]',row['t']):row['cn']='期刊'
        row['g']=topic(row['t'])
        if MF.search(row['t']):row['mf']=1
        merge(db,[row])
        row['id']=db[-1]['id']
        changes.append(row)
    return changes,pending


def link(db,found,changes,online=True):
    mapping={v:p['id'] for p in db for v in (p['id'],p.get('oaId')) if v}
    extra={}
    ids=[]
    for p in changes:
        target=p.get('oaId') or p.get('id')
        if target and re.fullmatch('W[0-9]+',target):ids.append(target)
    for p in found:
        if p.get('id') in mapping:
            extra.setdefault(mapping[p['id']],set()).update(mapping[v] for v in p.get('r',[]) if v in mapping)
    if ids and online:
        try:
            raw=get('https://api.openalex.org/works',filter='cites:'+'|'.join(ids),select='id,referenced_works',per_page=200)
            for x in json.loads(raw)['results']:
                src=x['id'].split('/')[-1]
                if src in mapping:
                    extra.setdefault(mapping[src],set()).update(mapping[r.split('/')[-1]] for r in x['referenced_works'] if r.split('/')[-1] in ids)
        except Exception:
            print('Incoming links unavailable, preserving all known references')
    for p in db:
        refs=extra.get(p['id'],set())-set(p['r'])-{p['id']}
        if refs:changes.append(dict(match=p['id'],r=sorted(refs)))


def render(s,changes,success,missing):
    if not success:raise ValueError('No successful sources')
    db=records(s)
    original=copy.deepcopy(db)
    merge(db,changes)
    if len(db)-len(original)>30:raise ValueError('Large batch requires review')
    for p,q in zip(original,db):
        if p['id']!=q['id'] or not set(p['r'])<=set(q['r']):raise ValueError('Existing record lost')
    for p in db[len(original):]:
        if not safe(p):raise ValueError('Invalid new record')
    changed=db!=original
    if changed:
        body=json.dumps(db,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<',r'\u003c')
        s=DB_PATTERN.sub(lambda m:'const DB='+body+';',s)
    for tag in (['updated','checked'] if changed else ['checked']):
        s,n=re.subn(r'<time id="'+tag+r'" datetime="[^"]+">[^<]+</time>',
                    f'<time id="{tag}" datetime="{TODAY}">{TODAY}</time>',s)
        if n!=1:raise ValueError('Missing date')
    status=', '.join(success)
    unavailable=', '.join(missing)
    # Display actual source coverage next to the methods in the bilingual guide.
    info=f'<p id="scanSources" class="lite"><span>本次检索</span> · {status}'
    if missing:info+=f'<br><span>未能访问</span> · {unavailable}'
    info+='</p>'
    if 'id="scanSources"' in s:
        s=re.sub('<p id="scanSources"[^>]*>.*?</p>',lambda m:info,s)
    else:
        start=s.index('</dialog>',s.index('<dialog id="help">'))
        s=s[:start]+info+s[start:]
    if records(s)!=db:raise ValueError('Data encoding failed')
    return s


def main():
    s=PAGE.read_text()
    db=records(s)
    validate(db)
    found,counts,errors=scan()
    wf=Path(sys.argv[1])
    if wf.is_file():
        data=json.loads(wf.read_text())
        rows=data['papers']
        if data['pages']<3:errors['Wanfang remaining']='incomplete search'
        counts['Wanfang']=len(rows)
        found+=rows
    else:errors['Wanfang']='No public results available'
    for p in list(found):
        if 'summary' in p and p['source']=='arXiv' and p.get('published_doi') and DOI.fullmatch(doi(p['published_doi'])):
            # A previously indexed preprint can now have a publication DOI.
            if not any(x.get('ax')==p['ax'] for x in db):continue
            if any(doi(x['d'])==doi(p['published_doi']) for x in db):continue
            try:
                item=get_oa(json.loads(get('https://api.openalex.org/works/https://doi.org/'+quote(doi(p['published_doi']),safe='/'))))
                if item['kind']=='article':found.append(dict(source='OpenAlex',**item))
            except Exception:pass
    if not any(counts.values()):
        raise ValueError('No usable literature feed. Nothing published.')
    ai=Classifier()
    decisions=[]
    changes,pending=decide(db,found,ai=ai,decisions=decisions)
    audit=ai.report(decisions)
    calls=len(ai.cache)
    added_ai=sum(row['action']=='include' for row in decisions)
    if not ai.ready or ai.errors:
        print('::warning::AI screening unavailable or incomplete. Unclassified papers are held for review.')
    print('AI status',ai.status,'inferences',calls,'counts',audit['counts'],flush=True)
    if 'GITHUB_OUTPUT' in os.environ:
        with open(os.environ['GITHUB_OUTPUT'],'a') as f:
            print(f'ai={ai.status} {calls} texts, {added_ai} accepted',file=f)
    link(db,found,changes)
    labels={'arXiv':['arXiv'],'Wanfang':['Wanfang']}
    for service in ('Crossref','OpenAlex'):
        for lang in ('EN','ZH'):
            labels[f'{service} ({lang})']=[service+' '+q for q in QUERIES if q.isascii()==(lang=='EN')]
    ok=[k for k,v in labels.items() if any(q in counts for q in v)]
    missing=[k for k,v in labels.items() if any(q in errors for q in v)]
    if 'Wanfang remaining' in errors:missing.append('Wanfang (partial)')
    result=render(s,changes,ok,missing)
    added=sum('match' not in p for p in changes)
    report={'ai':audit,'date':str(TODAY),'counts':counts,'failed_queries':list(errors),'unavailable':missing,'updates':changes,
            'review':[ {k:p[k] for k in ('source','t','d','ax','wf','y') if p.get(k)} for p in pending
                       if not any(q['action']=='exclude' and q['source']==p['source'] and q['t']==p['t'] for q in decisions)]}
    Path('report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    summary='## Ranking & Selection Atlas · '+str(TODAY)+'\n\nSources checked: '+', '.join(ok)+'\n\nUnavailable: '+(', '.join(missing) or 'none')+f'\n\nAdded: {added} · Pending candidates: {len(report["review"])}\n'
    summary+=f"\nAI screening: {ai.status} · {calls} distinct inferences · {len(ai.controls)} control examples\n"
    summary+='\n'.join(f'- {k}: {v}' for k,v in audit['counts'].items())+'\n'
    summary+='\nSee screening-report/report.json for labels, evidence and disagreements.\n'
    if missing:print('::warning::Unavailable: '+', '.join(missing))
    if 'GITHUB_STEP_SUMMARY' in os.environ:Path(os.environ['GITHUB_STEP_SUMMARY']).write_text(summary)
    print(summary)
    PAGE.write_text(result)


if __name__=='__main__':main()
