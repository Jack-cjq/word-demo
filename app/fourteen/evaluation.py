"""Read-only reproducible review sample. No generation calls or reference report access."""
import argparse
import json
import re
from collections import defaultdict,Counter
from itertools import zip_longest
from atlas.claims import amounts,sentences
from fourteen.evidence import Evidence
from fourteen.skills import extend,resolve
from studio.store import read
from studio.rows import expanded_rows
from ten.planning import ROOT
from ten.run import fingerprint
from settings import check

def sample(items,limit):
    strata=defaultdict(list)
    for v in sorted(items,key=lambda v:fingerprint((v['code'],v['line']))):
        strata[v['risk'],v['kind'],v['code'].split('.')[0]].append(v)
    pools=[strata[k] for k in sorted(strata,key=lambda k:(k[0]!='优先',k))]
    return [row for group in zip_longest(*pools) for row in group if row][:limit]

def inspect(p,r):
    idx={x['id']:x for x in p['items']}
    by_code={n['code']:n for n in r['nodes']}
    ev=Evidence(p,r['stats'],r['research']['sources'])
    issues={(a['code'],a['line']) for a in r['quality']['issues']}
    excluded={a['line'] for a in r['audits']}|{line for _,line in issues}
    derived={k:[] for k in idx}
    extend(idx,derived)
    def prepare(code,line,ids):
        kind,hits=ev.locate(line,ids)
        risk='优先' if re.search('超标|超过|达标|最高|相反|增加|降低|最小|敏感|保护|必须|符合|导致|制约|可能|最大|升高',line) else '常规'
        return dict(code=code,line=line,kind=kind,hits=hits,risk=risk,ids=ids)

    alerted={}
    for issue in r['quality']['issues']:
        if issue['reason']=='需跨行或查文件复核':
            k,t=issue['code'],issue['line']
            alerted[k,t]=prepare(k,t,by_code[k]['ids'])
    other={}
    for n in r['nodes']:
        for part in n['body']:
            for t in sentences(part):
                if len(t)>14 and t not in excluded and amounts(t):
                    other[n['code'],t]=prepare(n['code'],t,n['ids'])
    disputes=[]
    for a in r['audits']:
        if a['decision']!='冲突':continue
        code=a.get('origin',a['code'])
        g=next((g for g in r['groups'] if g['code']==code),None)
        ids=g['ids'] if g else [k for k,x in idx.items() if str(x.get('chapter'))==code.split('.')[0]]
        outcome,why,proof=resolve(a['line'],[dict(v,k=k) for k in ids for v in derived[k]])
        disputes.append(dict(prepare(code,a['line'],ids),action=outcome,reason=why,initial=a['why'],
            found=any(a['line'] in s for n in r['nodes'] for s in n['body']),proof=proof))
    selected={'跨行或文件':sample(alerted.values(),20),'未报警量值':sample(other.values(),10),'初判冲突':disputes}
    for group in selected.values():
        for v in group:
            for ref in v['hits']:
                if 'k' not in ref:continue
                grid=expanded_rows(idx[ref['k']])
                check(ref['rows'] and min(ref['rows'])>0 and max(ref['rows'])<=len(grid),'行定位越界')
                ref['title']=idx[ref['k']]['title']
                ref['header']=grid[0]
                ref['values']=[grid[i-1] for i in ref['rows']]
                if 'calc' in ref:ref['operation']=r['stats'][ref['k']][ref['calc']]
    return dict(profile=p['profile'],edition=p['edition'],revision=r['revision'],
                input=fingerprint(p['items']),matched=dict(Counter(v['kind'] for v in alerted.values())),
                pool=[len(alerted),len(other)],selected=selected)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('projects',nargs='+')
    args=parser.parse_args()
    result=[]
    for key in args.projects:
        check(re.fullmatch('[a-f0-9]{32}',key),'项目编号有误')
        folder=ROOT/key
        result.append(inspect(read(folder,'project'),read(folder,'output')))
    print(json.dumps(result,ensure_ascii=False,indent=2))
