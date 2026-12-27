"""Post-publication checks use the actual revision, not the generation plan."""
from settings import check
from atlas.claims import terms
from studio.rows import expanded_rows
from eleven.relations import clean
from eleven.repair import CONDITION,MECHANISM,VERIFY

def validate(p,r):
    idx={x['id']:x for x in p['items']}
    by={n['code']:n for n in r['nodes']}
    check(len(by)==len(r['nodes']),'章节编号冲突')
    links=[]
    for node in by.values():
        if not node.get('route') or node.get('edited'):continue
        route=node['route']
        chapters={idx[z['k']]['chapter']for z in route}
        check(len(chapters)==len(route),'关联来源未跨章')
        obj=node['title'].removesuffix('的关联条件')
        for z in route:
            grid=expanded_rows(idx[z['k']])
            value=clean(grid[z['row']-1][z['col']-1])
            check(obj in value,'跨章出处与对象不符 '+obj)
        if obj not in clean(''.join(node['body'])):
            r['quality']['issues'].append(dict(code=node['code'],line=obj,reason='关联对象须回查'))
        links.append(dict(code=node['code'],object=obj,ends=route))
    cards=[]
    for group in r['groups']:
        prefix=group['code']
        text='\n'.join(para for c,n in by.items() if (c==prefix or c.startswith(prefix+'.')) and not n['proof'] for para in n['body'])
        anchors=terms(' '.join(idx[k]['title']+str(idx[k]['grid']) for k in group['ids']))
        facets=dict(原始对象=bool(terms(text)&anchors),影响解释=bool(MECHANISM.search(text)),适用边界=bool(CONDITION.search(text)),验证手段=bool(VERIFY.search(text)))
        cards.append(dict(code=prefix,facets=facets,question=group['question'],linked=any(x['code'].startswith(prefix+'.')for x in links)))
    for row in r['repairs']:
        row['retained']=row['accepted'] and any(row['body'] in para for c,n in by.items() if c.startswith(row['code']+'.') or c==row['code'] for para in n['body'])
    q=r['quality']
    q.update(links=links,facets=cards,repairs=r['repairs'],chains=sum(len(v['ends'])>=3 for v in links),
        reviewedChains=len(r['chains']),isolated=[dict(k=k,**v) for k,arr in r['stats'].items() for v in arr if '隔离' in v['method']])
