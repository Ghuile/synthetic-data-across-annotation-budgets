"""Document data sourced from the recomputed comparisons."""
from analysis.synthesis import csvout, read, ROOT, groups, join
import re,unicodedata
def generate(out,stats):
 def table(name,rows):
  (out/(name+'.tex')).write_bytes((''.join(' & '.join(map(str,row))+r' \\'+'\n' for row in rows)).encode())
 def parts(k,f):
  return [stats['r6'][k][t] for t in f.split()]
 table('matched',[[label,*parts(k,'families n smaller same larger shortfall')] for k,label in [
  ('all','All comparable'),('equal','Identical complete grids'),('uniform','Strict gains at all levels'),('uniform_without_sky','Also omit SkyScenes')]])
 table('bundles',[[name,*parts(k+'_all','n'),*parts(k+'_any','n'),*parts(k+'_all','smaller same shortfall')] for k,name in [('original','Each class separately'),('combined','Both classes together')]])


 exhibit_index(out)
from urllib.parse import urlparse
def clean(s):
    s=unicodedata.normalize('NFC',' '.join(s.split()))
    s=s.replace('→',' to ').replace('≤','<=').replace('≥','>=')
    return ''.join({'&':r'\&','%':r'\%','_':r'\_','#':r'\#','$':r'\$','{':r'\{','}':r'\}','~':r'\textasciitilde{}','^':r'\textasciicircum{}','\\':'/'}.get(z,z) for z in s)
def href(raw, label):
    """Validate the original URI before quoting it for hyperref."""
    if not re.fullmatch(r"[A-Za-z0-9._~:/?#&%=+,\-()!;']+",raw) or raw.count('#')>1:
        raise ValueError(('Invalid URL characters', raw))
    if re.search(r'%(?![0-9a-fA-F]{2})|%(?:0[0-9a-f]|1[0-9a-f]|7f)',raw,re.I):
        raise ValueError(('Invalid URL encoding',raw))
    parts=urlparse(raw)
    if (parts.scheme not in ('http','https') or not parts.hostname
        or not re.fullmatch(r'[A-Za-z0-9.-]+(?::[0-9]+)?',parts.netloc)
        or any(not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]*[a-z0-9])?',p) for p in parts.hostname.split('.'))
        or parts.port==0):
        raise ValueError(('Invalid URL authority',raw))
    url=raw.replace('%',r'\%').replace('#',r'\#')
    return r'\href{'+url+'}{'+label+'}'

def verify_appraisals(app, rows):
    relevant=groups([x for x in rows if x['tier'] in ('qualified','strict')],'family')
    if len(app)!=len(relevant) or {x['family'] for x in app}!=set(relevant):
        raise ValueError('Appraisal family set differs from comparable trajectories')
    for x in app:
        family=relevant[x['family']]
        counts=(len(family),sum(v['result']=='smaller' for v in family))
        if x['report_id'] not in {v['report_id'] for v in family} or counts!=(int(x['series']),int(x['smaller'])):
            raise ValueError(('Appraisal disagreement',x['family'],counts))

def segment(s,n):
    return s if len(s)<=n else s[:n-3].rsplit(' ',1)[0].rstrip(' ,.')+'...'
def exhibit_index(out):
    def lines(f):return read(out/(f+'.csv'))
    ledger=read('data/reports.csv')
    reports={x['report_id']:x for x in ledger}
    assert len(reports)==len(ledger)
    app=sorted(read('provenance/r6/family_appraisal.csv'),key=lambda x:x['study'])
    from collections import Counter
    measured={d:lines(d) for d in 'ABC'}
    verify_appraisals(app,measured['A'])
    totals={d:Counter(x['report_id'] for x in measured[d]) for d in measured}
    for rows in measured.values():
        assert all(row['family']==reports[row['report_id']]['selection_study_id'] for row in rows)
    panels=groups(read('provenance/r6/panels.csv'),'report_id')
    raw=groups(read('data/grid_observations.csv'),'report_id')
    index=[];frag=[]
    source=groups(read('provenance/r6/source_index.csv'),'report_id')
    assert source.keys()==reports.keys() and all(len(items)==1 for items in source.values())
    corrections=read('provenance/r7/index_notes.csv')
    notes={x['report_id']:x for x in corrections}
    assert len(notes)==len(corrections) and notes.keys() <= reports.keys()
    partial={row['report_id'] for row in lines('current_partial') if int(row['active_partial'])}
    counts=groups(lines('claim_links'),'report_id')
    for n,cov in enumerate(sorted(lines('source_coverage'),key=lambda x:(x['title'].casefold(),x['report_id'])),1):
        rid=cov['report_id'];x=reports[rid];sc=source[rid][0];g=raw[rid];a=counts[rid]
        assert cov['title']==sc['title']==x['title'] and cov['family']==sc['family']==x['selection_study_id'],rid
        assert all(int(cov[d])==totals[d][rid] for d in totals),rid
        links=[y for y in a if y['design'] in 'ABC']
        tiers=join(sorted({y['populations'].split('|')[-1] for y in links}))
        availability=join(sorted({y['archive'] for y in links}))
        edition=join(sorted({y['extraction'] for y in links}))
        # The first locator is printed. Prioritise contributing series over a held scenario.
        contributing={y['key'] for y in links}
        locations=sorted(g,key=lambda y:y['key'] not in contributing)
        where=join(y['locator'] for y in locations) or join(y['locator'] for y in panels[rid])
        pointers=join(y['url'] for y in g) or join(y['source'] for y in panels[rid]) or sc['source']
        char=join(sorted({y['task'] for y in g})) or x['domain'] or 'domain unreported'
        flag=bool(links)
        pub=x['venue'] or 'venue unresolved'
        typ=edition or ('screened copy' if panels[rid] else 'record only')
        record=sc['source']
        evidence=pointers.split('|')[0]
        if flag:
            assert evidence in {u for item in links for u in item['source'].split('|')},rid
        authors, note = x['authors'], sc['issue']
        if rid in notes:
            edit=notes[rid]
            assert edit['record_url']==record and edit['code']==sc['code']
            note=edit['note']
            if edit['extraction_url']:
                assert edit['recorded_authors']==authors and edit['extraction_authors']
                assert edit['extraction_url'].removesuffix('v3')==evidence
                authors=edit['extraction_authors']
                evidence=edit['extraction_url']
                pointers=join([evidence,pointers])
                typ='arXiv v3'
        host=urlparse(evidence).netloc.removeprefix('www.')
        if not flag and 'arxiv' in host:typ='arXiv'
        short=segment(where.split('|')[0],64) if where else 'No score panel used'
        issue=join(sorted({z for y in g for z in ('architecture','initialization','optimization','exposure','access','evaluation') if y[z]!='matched'}))
        issue=issue or ('conflicting control' if flag else 'no eligible quantitative contrast')
        if not flag:issue='context only'
        if not x['doi']:issue+=' / DOI unrecorded'
        index.append(dict(number=n,active_partial=int(rid in partial),report_id=rid,family=x['selection_study_id'],legacy_code=sc['code'],title=x['title'],authors=authors,year=x['year'],venue=pub,
           publication_status=x['publication_status'],doi=x['doi'] or 'unrecorded',source=sc['source'],record_url=record,evidence_url=evidence,issue=note,extraction=typ,
           sources_read_or_recorded=pointers,locator=where or 'no score panel',score_availability=availability or 'no contribution',
           task_or_domain=char,domain=x['domain'],model=join(y['model'] for y in g),unit=cov['units'],benchmark=join(y['benchmark'] for y in g),
           review=cov['review'],scope=cov['source_coverage'],panels=cov['panel_ids'],A=cov['A'],B=cov['B'],C=cov['C'],control_tiers=tiers or 'context',
           control_limits=issue,exposure=x['exposure'],uncertainty=x['uncertainty']))
        if (n-1)%5==0:
            frag.append(r'\clearpage\noindent{\large\bfseries Study index}\hfill{\color{ink}\bfseries '+f'{n:03d}--{min(n+4,len(reports)):03d}'+r'}\par\smallskip\hrule\medskip')
        title=clean(x['title'])
        code=clean(x['selection_study_id'])
        assessment=(r'\textbf{A '+cov['A']+' / B '+cov['B']+' / C '+cov['C']+'}' if flag else 'Context')
        info=clean(str(x['year'])+' / '+segment(pub,50)+' / '+segment(char.replace('_',' '),37))
        if rid in partial:
            assessment+=r' \textit{(partial)}'
        identifier=re.search(r'\d{4}\.\d{4,5}(v\d+)',evidence)
        label=typ
        if identifier and 'arxiv' in host.lower() and identifier[1] not in typ:
            label+=' '+identifier[1]
        desc=clean(label.replace('|',', '))+' via '+href(evidence,clean(host))
        risk=clean(issue.replace('|',', '))
        link=href(record,title)
        assert re.fullmatch('[A-Za-z0-9-]+',rid)
        location=r'\hypertarget{study-'+rid+r'}{{\color{ink}\bfseries '+f'{n:03d}'+'}}'
        frag.append(r'\noindent\begin{minipage}{\linewidth}\small\raggedright '+location+r'\quad '+assessment+r'\hfill '+code+r'\par \textbf{'+link+r'}\par '+info+r'\par '+desc+r' $\cdot$ '+clean(short)+r'\par '+r'\emph{Limits.} '+risk+r'\end{minipage}\par\medskip')
    assert len(index)==len(reports)==len({x['report_id'] for x in index})
    csvout(out,'study_index',index)
    (out/'study_index.tex').write_bytes(('\n'.join(frag)+'\n').encode())
    # Every family is described using the same domains.
    qa=[]
    for i,x in enumerate(app):
        if i==0:qa.append(r'\par\bigskip')
        if i%4==1:qa.append(r'\clearpage\noindent{\large\bfseries Family appraisal}\hfill{\color{ink}'+str(i+1)+'--'+str(min(len(app),i+4))+r'}\par\smallskip\hrule\medskip')
        qa.append(r'\noindent{\bfseries\color{ink} '+clean(x['study'])+r'}\hfill '+x['smaller']+' / '+x['series']+r' smaller\par\smallskip')
        qa.append(r'{\small\raggedright\noindent '+r'\par\noindent '.join(r'\textbf{'+l+'.} '+clean(x[f]) for l,f in [
            ('Measurement','measurement_validity'),('Selection','selection'),('Access and exposure','real_access_exposure'),('Evaluation','evaluation_leakage'),
            ('Reporting','reporting'),('Uncertainty','uncertainty'),('Implication','implication'),('Source','location')])+r'\par}\medskip')
    (out/'appraisal.tex').write_bytes(('\n'.join(qa)+'\n').encode())
    mixed=[x for x in lines('shared_targets') if x['mixed']=='1']
    items=[]
    for i,(ident,cases) in enumerate(sorted(groups(mixed,'target_id').items())):
        # Leave space for S7's introduction on the first page.
        if i == 0 or (i + 1) % 6 == 0:
            stop = min(i + (5 if i == 0 else 6), len({z['target_id'] for z in mixed}))
            items.append((r'\par\bigskip' if i == 0 else r'\clearpage') +
                         r'\noindent{\large\bfseries Shared references}\hfill '+
                         str(i+1)+'--'+str(stop)+r'\par\smallskip\hrule\medskip')
        x=cases[0]
        title=clean(x['benchmark']+' / '+x['classes']+' / '+x['metric'])
        items.append(r'\noindent{\small\raggedright\textbf{\color{ink}'+str(i+1)+'. '+title+r'}\par\noindent '+clean(ident)+' / '+clean(x['model'])+r'\par\noindent Target '+x['target']+' at '+x['anchor_budget']+' '+clean(x['unit'])+r'.\par\noindent '+r'\par\noindent '.join(clean(y['variant']+' / '+y['regime'])+r'\quad '+y['real_min']+' / '+(y['assisted_min'] or '--')+r' ('+y['result']+')' for y in cases)+r'\par}\medskip')
    (out/'mixed_targets.tex').write_bytes(('\n'.join(items)+'\n').encode())


