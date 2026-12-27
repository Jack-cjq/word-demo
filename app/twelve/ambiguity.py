"""Do not turn a shortened object label or a shared measurement into a unique maximum."""
from collections import defaultdict
from decimal import Decimal
import re
from atlas.claims import sentences
from studio.rows import expanded_rows
from ten.checks import num
from twelve.analysis import fact

FLAG='时序对象缩写及合并值核查'
PEAK='按作业对象定位浓度与面积峰值'

def check_series(x):
    grid=expanded_rows(x)
    if len(grid)<4 or '时刻'not in grid[0][0]:return []
    c=next((j for j,v in enumerate(grid[0])if '最大浓度' in v),None)
    if not c or c!=3:return []
    rows=defaultdict(list)
    for i,r in enumerate(grid[2:],3):
        if r[2] and r[2]!='同左' and r[0]:rows[r[2]].append((i,r))
    variants={s:[v for v in rows if v!=s and v.startswith(s)]for s in rows}
    variants={k:v for k,v in variants.items()if v}
    spans=defaultdict(list)
    for a,b,right,d in x['merges']:
        if b>2 and d>b and a>=c+1 and len({r[2]for r in grid[b-1:d]})>1:
            spans[b,d].append(a)
    if not variants and not spans:return []
    out=[]
    for short,names in variants.items():
        terms=[];ids=[]
        for label in [*names,short]:
            entries=[(i,r)for i,r in rows[label] if num(r[c]) and not any(b<=i<=d and c+1 in cols for (b,d),cols in spans.items())]
            if not entries:continue
            i,r=max(entries,key=lambda z:Decimal(z[1][c]))
            terms.append(f'“{label}”在{r[0]}列为{r[c]}')
            ids.extend(j for j,_ in entries)
        if len(terms)>1:
            text='比较'+grid[0][c].strip()+'，按原标识分别取未合并记录的最高值，'+'，'.join(terms)+'。须核实短名称是否与全称指同一工况，核清前不能合报峰值时刻。'
            out.append(fact(FLAG,text,ids,[1,3,c+1]))
    for (b,d),cols in spans.items():
        obj='、'.join('“'+r[2]+'”'for r in grid[b-1:d])
        values=[(grid[1][j-1]if grid[1][j-1]not in ('','同左')else grid[0][j-1])+'为'+grid[b-1][j-1]for j in cols if num(grid[b-1][j-1])]
        when=grid[b-1][0] if grid[b-1][0]==grid[d-1][0] else grid[b-1][0]+'至'+grid[d-1][0]
        text=f'{when}的{obj}共用合并栏。'+('、'.join(values)+'。'if values else '')+'在确认共用值的物理含义前，不分别归作各对象的独立观测。'
        out.append(fact(FLAG,text,range(b,d+1),[1,3,*cols]))
    return out

def guard(x,stats):
    flags=check_series(x)
    if not flags:return
    shared={i for a,b,c,d in x['merges'] if a>=4 and d>b and b>2 for i in range(b,d+1)}
    stats[:]=[a for a in stats if a['method'] not in (PEAK,FLAG) and not shared.intersection(a['rows'])]+flags

def filter_overreach(p,r):
    affected=[x for x in p['items']if any(v['method']==FLAG for v in r['stats'].get(x['id'],[]))]
    for x in affected:
        key=x['id']
        cue=re.split(r'各|不同|[（(]',x['title'])[0]
        words={v[2]for v in x['grid'][2:]if len(v[2])>=3}
        prefix=cue
        for size in range(2,len(cue)-1):
            if cue[-size:]in x['grid'][0][1]:prefix=cue[:-size]
        values={v for row in x['grid'][2:]for v in row[3:]if num(v) and len(v)>=4}
        for n in r['nodes']:
            if n['proof'] or n.get('edited'):continue
            if n['ids']==[key] and key not in n['assets'] and n['title']==x['title']:
                r['veto'].append(dict(code=n['code'],line=''.join(n['body']),reason='原表共用值或对象缩写，改以可核实的对照关系表述'))
                n['body']=[f'《{x["title"]}》应先按作业对象核对标识与共用栏，再区分各时刻的作业状态。若不核查原始计算输出，可能将同一结果重复分配给多个对象，进而误判控制工况。']
                continue
            result=[]
            for para in n['body']:
                keep=[]
                for s in sentences(para):
                    hit=(len(prefix)>=3 and prefix in s) or any(w in s for w in words)
                    if key in n['ids'] and values.intersection(re.findall(r'\d+(?:\.\d+)?',s)):hit=True
                    if hit and re.search('峰值|最高值|极值',s) and not re.search('待核|不能确定|尚需核实',s):
                        r['veto'].append(dict(code=n['code'],line=s,reason='存在短名称或跨对象合并，不能判定独立峰值'))
                        if n['title']=='综合研判':
                            keep.append('局部浓度与扩散面积分别反映强度与范围，核定控制时刻前还需将共用数值分解到对应作业对象。')
                    else:keep.append(s)
                if keep:result.append(''.join(keep))
            n['body']=result
