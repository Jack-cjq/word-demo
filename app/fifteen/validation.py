"""Replay immutable decision packets, identify cell-unit collisions, and measure risk routing."""
from collections import Counter,defaultdict
from decimal import Decimal
import re
from studio.rows import expanded_rows
from settings import check
from ten.checks import num
from ten.run import fingerprint

# Column-specific units only. Do not infer units of a total from a table caption.
UNITS=r'万元|万尾|万株|万吨|万千瓦时|公顷|千米|公里|吨|千克|立方米|平方米|mg/L|μg/m³|dB|MW|MWh|km|ha|kg|m³|m²'
MEASURE=re.compile(r'(?<![\d.])([+-]?\d+(?:\.\d+)?)\s*('+UNITS+r')(?![a-zA-Z/²³])')
LABEL=re.compile(r'(?:^|[（(：:])\s*('+UNITS+r')(?:/年)?\s*[）)]?$')
def unit_cells(p,types):
    result=defaultdict(lambda:defaultdict(list))
    for x in p['items']:
        k=x['id']
        if x['kind']!='table':continue
        grid=expanded_rows(x)
        depth=types[k]['header']
        for j in range(len(grid[0])):
            units={m[1] for row in grid[:depth] if (m:=LABEL.search(row[j]))}
            if len(units)!=1:continue
            unit=units.pop()
            for i,row in enumerate(grid[depth:],depth+1):
                if num(row[j]):
                    result[k][Decimal(row[j])].append(dict(k=k,row=i,col=j+1,unit=unit,subject=row[0]))
    return result

def compare(cells,claims):
    """Candidates, not automatic replacements. A repeated number can belong to unrelated rows."""
    totals=Counter()
    different=[]
    for uid,c in claims.items():
        if c['kind']=='复算原句':continue
        for value,u in MEASURE.findall(c['line']):
            matches=[pos for k in (c['ids'] or cells) for pos in cells.get(k,{}).get(Decimal(value),[])]
            if not matches:
                totals['无直接列证据']+=1
                continue
            same=[v for v in matches if v['unit']==u]
            if same:totals['同值同单位']+=1
            else:
                totals['同值不同单位']+=1
                different.append(dict(claim=uid,line=c['line'],code=c['code'],measure=value+u,candidates=matches[:4]))
    return dict(counts=totals,review=different)

def verify(run,p,r):
    graph=r['analysis'];nodes=graph['decision']['nodes']
    check(r['library15']==run['library'] and run['recipe']=='v15.1-'+fingerprint(run['library']),'知识库快照与编制时不一致')
    grids={x['id']:expanded_rows(x) for x in p['items'] if x['kind']!='image'}
    for v in nodes:
        body=grids[v['k']]
        check(1<=v['row']<=len(body) and 1<=v['col']<=len(body[v['row']-1]),'跨表候选坐标越界')
        if '关联' not in v['tags']:
            check(v['text'] in body[v['row']-1][v['col']-1],'决策依据与来源单元格不一致')
    known={fingerprint(v)for v in nodes}
    for m in graph['mandates'].values():
        for v in m['pack']:
            check(fingerprint(v)in known and v['k'] in m['ids']+m['depends'],'选中依据无法回放')
    report=compare(unit_cells(p,graph['types']),r['lineage']['claims'])
    return dict(risks=r['quality']['decision15']['risks'],candidates=len(nodes),
                linked=len(graph['decision']['links']),units=report['counts'])
