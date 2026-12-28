"""Statement lineage. A unique numeric location is not a verified causal claim."""
from collections import defaultdict,Counter
from itertools import combinations
from atlas.claims import amounts,terms,sentences
from studio.rows import expanded_rows
from ten.run import fingerprint
from fourteen.skills import resolve
import re

def compact(s):
    return re.sub(r'\s+','',s)

class Evidence:
    def __init__(self,p,stats,policies):
        self.items={x['id']:x for x in p['items'] if x['kind']!='image'}
        self.hashes={k:fingerprint(x['grid']) for k,x in self.items.items()}
        self.rows={}
        self.values=defaultdict(set)
        self.stats=stats
        self.policies=policies
        for k,x in self.items.items():
            for i,row in enumerate(expanded_rows(x),1):
                values={j:amounts(cell) for j,cell in enumerate(row,1)}
                words=terms(' '.join(row))
                self.rows[k,i]=(values,words)
                for v in set().union(*values.values()):self.values[v].add((k,i))

    def locate(self,line,ids):
        nums=amounts(line)
        if not nums:return '文字判断',[]
        for src in self.policies:
            if src['name'] in line and nums<=amounts(src['meaning']+src['date']+src['name']+src['number']):
                return '文件线索',[dict(policy=src['id'],name=src['name'],url=src['url'])]
        keys=set(ids) if ids else set(self.items)
        hits=[]
        for k in sorted(keys):
            for i,v in enumerate(self.stats.get(k,[])):
                if compact(line) in compact(v['text']):
                    hits.append(dict(k=k,rows=v['rows'],cols=v['columns'],calc=i))
        if len(hits)==1:return '复算原句',hits
        candidates=defaultdict(set)
        for value in nums:
            for key in self.values.get(value,()):
                if key[0] in keys:candidates[key].add(value)
        if not candidates or nums-set().union(*candidates.values()):return '需补查',[]
        words=terms(line)
        def score(loc):
            return len(self.rows[loc][1]&words)
        def ref(loc):
            k,i=loc
            return dict(k=k,rows=[i],cols=[j for j,v in self.rows[loc][0].items() if v&nums])
        complete=[loc for loc,m in candidates.items() if m==nums]
        if complete:
            best=max(map(score,complete))
            same=sorted(loc for loc in complete if score(loc)==best)
            return ('单行定位' if best and len(same)==1 else '同值待辨'),[ref(loc) for loc in same[:4]]
        # For common years and repeated small values do not fabricate a pair.
        if len(candidates)>96:return '多义待查',[]
        pairs=[]
        for a,b in combinations(sorted(candidates),2):
            if candidates[a]|candidates[b]!=nums or not (score(a) and score(b)):continue
            pairs.append((score(a)+score(b),a,b))
        if not pairs:return '需补查',[]
        pairs.sort(reverse=True)
        _,a,b=pairs[0]
        if len(pairs)>1 and pairs[0][0]==pairs[1][0]:return '多义待查',[]
        return ('跨行候选' if a[0]==b[0] else '跨表候选'),[ref(a),ref(b)]

def replay(p,r):
    from fourteen.skills import extend
    idx={x['id']:x for x in p['items']}
    derived={k:[] for k in idx}
    extend(idx,derived)
    evidence=Evidence(p,r['stats'],r['research']['sources'])
    reasons=Counter()
    findings=[]
    for issue in r['quality']['issues']:
        if issue['reason']!='需跨行或查文件复核':continue
        n=next(n for n in r['nodes'] if n['code']==issue['code'])
        label,refs=evidence.locate(issue['line'],n['ids'])
        reasons[label]+=1
    for a in r['audits']:
        if a['decision']!='冲突':continue
        g=next((g for g in r['groups'] if g['code']==a.get('origin',a['code'])),None)
        ids=g['ids'] if g else [k for k,x in idx.items() if str(x.get('chapter'))==a['code'].split('.')[0]]
        outcome,why,_=resolve(a['line'],[v for k in ids for v in derived[k]])
        findings.append((a['code'],outcome,why))
    return dict(matches=dict(reasons),disputes=findings)

def index(p,r):
    q=r['quality']
    e=Evidence(p,r['stats'],r['research']['sources'])
    refs={};location={};counts=Counter()
    for n in r['nodes']:
        for i,paragraph in enumerate(n['body']):
            for j,line in enumerate(sentences(paragraph)):
                label,sources=e.locate(line,n['ids'])
                uid=f"{n['code']}/{i}/{j}"
                refs[uid]=dict(code=n['code'],index=i,line=line,kind=label,sources=sources,ids=n['ids'],
                               signature=fingerprint(line),locked=bool(n.get('edited')))
                location[n['code'],line]=uid
                counts[label]+=1
    for v in r.get('publication14',[]):
        for line in sentences(v['text']):
            uid=location.get((v['code'],line))
            if not uid:continue
            counts[refs[uid]['kind']]-=1
            refs[uid].update(kind='复算原句',sources=[dict(k=v['k'],rows=v['rows'],cols=v['columns'],formula=v['formula'])])
            counts['复算原句']+=1
    q['publication14']=r.get('publication14',[])
    for item in q['issues']:
        uid=location.get((item['code'],item['line']))
        if uid:
            item.update(claim=uid,match=refs[uid]['kind'])
    r['lineage']=dict(claims=refs,hashes=e.hashes)
    q['locations']=dict(counts)
    q['arbitrations']=r.get('arbitrations',[])
    q['mandates']=r['analysis']['mandates']
    q['researchLog']=r['research'].get('log',[])
    q['controls']=r.get('controls',[])
    q['locks']=[n['code'] for n in r['nodes'] if n.get('edited')]
    q['history']=r.get('history',[])
    q['revisit']=r.get('revisit',[])
    q['manual']=r.get('manual',{})
    from fourteen.verification import crosscheck
    crosscheck(r)
