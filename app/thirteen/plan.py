"""Allocate explanation to uncovered comparisons, not to document length."""
import re
from collections import Counter
from thirteen.semantic import describe
from thirteen.compute import enrich
from thirteen.methods import search
from eleven.relations import graph,assign
from eleven.chains import paths
from twelve.planner import candidates

def network(p,idx,types):
    edges=[]
    for e in graph(p):
        a,b=[types[z['k']]for z in e['ends']]
        if any(re.search('通讯|联系|成员情况|电话',t['title']) for t in (a,b)):continue
        warnings=[]
        for field,label in [('stage','工况'),('periods','年份')]:
            if a[field] and b[field] and not set(a[field])&set(b[field]):warnings.append(label+'不同')
        roles=[s['columns'][z['col']-1]['role'] for s,z in zip((a,b),e['ends'])]
        if any(v in ('判据','相对量','量值','时间') for v in roles):continue
        domains=set(a['domains']+b['domains'])
        path=[d for d in ('方案','设计','调度','排放','扩散','监测','预测','生态','声环境','受体','风险','实施') if d in domains]
        e.update(roles=roles,path=path,cautions=warnings,
                 score=round(e['score']+min(len(path),4)+3*('受体' in path)-2*len(warnings),2))
        edges.append(e)
    edges.sort(key=lambda e:-e['score'])
    return edges,list(paths(edges,idx)),assign(p,edges)

def budget(g,types,stats,idx):
    # Every item receives an observation and a boundary. Extra slots carry new obligations.
    items={}
    for k in g['ids']:
        t=types[k]
        targets={'基准与对象','适用边界'}
        if len(idx[k]['grid'])>2:targets.add('对象差异')
        if len(idx[k]['grid'])>15:targets.add('分组例外')
        if any(re.search('反向|差额|非等距|两期|异常|残差|极差|峰值',v['method']) for v in stats[k]):targets.add('反例')
        if set(t['domains'])&{'受体','风险','生态','扩散','方案','声环境','调度'}:targets.add('影响路径')
        items[k]=dict(granted=['基准与对象','适用边界'],targets=sorted(targets),chars=155)
    weights={'反例':8,'影响路径':6,'对象差异':4,'分组例外':5}
    remaining=95*len(items)+80
    used=Counter()
    while remaining>=65:
        opts=[]
        for k,item in items.items():
            for key in item['targets']:
                if key in item['granted']:continue
                cost=65 if key=='对象差异' else 80
                if cost>remaining:continue
                gain=weights[key]*(1+.12*min(len(stats[k]),4))/(1+.18*used[key])
                opts.append((gain/cost,k,key,cost))
        if not opts:break
        _,k,key,cost=max(opts)
        remaining-=cost
        used[key]+=1
        items[k]['granted'].append(key)
        items[k]['chars']+=cost
    return items

def design(p,idx,stats):
    types={k:describe(x)for k,x in idx.items() if x['kind']=='table'}
    enrich(p,stats,types)
    edges,routes,links=network(p,idx,types)
    plan={}
    for g in p['plan']:
        code=g['code']
        cards=search(p['profile'],g,types)
        allocations=budget(g,types,stats,idx)
        signals=candidates(g,stats)
        edge=links.get(code)
        score=sum(len(v['targets'])-2 for v in allocations.values())+2*bool(edge)
        deep=any('反例' in v['targets'] or '影响路径' in v['targets'] for v in allocations.values()) or score>=5
        plan[code]=dict(signals=signals,cards=cards,score=score,deep=deep,edge=edge,
                        question=cards[0]['ask'],allocation=allocations)
    return dict(plan=plan,edges=edges,routes=routes,types=types)
