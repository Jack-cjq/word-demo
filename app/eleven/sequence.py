"""A time label and an equipment state are separate fields, not a duration."""
from decimal import Decimal
import re
from studio.rows import expanded_rows
from ten.checks import num
from eleven.relations import clean
from atlas.claims import sentences

STATE={'开','停','启','关','开启','停止','关闭','运行','停机','开机','停运'}
DURATION=re.compile(r'(?:停(?:浚|机|车|运|工|产|止(?:作业|施工|排放|运行)?)|关机|关闭|开浚|开机|启动|开启)(?:后|已|约|达|至)?\s*\d+(?:\.\d+)?\s*(?:h|min|小时|分钟|时|秒钟)|(?:停浚|停机|开浚|开机|停工|停止作业)瞬间')
def clocks(x):
    if x['kind']!='table':return
    grid=expanded_rows(x)
    h=[clean(v) for v in grid[0]]
    t=next((j for j,v in enumerate(h) if re.fullmatch('(?:计算|模拟|记录|预测|观测)?时刻([（(].+?[）)])?',v)),None)
    if t is None:return
    for j in range(len(h)):
        if j==t:continue
        seq=[(i,r) for i,r in enumerate(grid[1:],2) if r[j] in STATE and r[t] and r[t]!=grid[0][t]]
        if len(seq)>1 and len({r[j] for i,r in seq})>1:return t,j,seq

def concurrent(x,t,s,seq):
    """Compare two named operations at one time and state without joining aliases."""
    from itertools import combinations
    h=x['grid'][0]
    grid=expanded_rows(x)
    names=[c for c in range(len(h)) if c not in (t,s) and
           all(re.fullmatch(r'[^\d\s-]{2,24}|[一-龥]',row[c]) and row[c]!='同左' for i,row in seq)]
    if len(names)!=1:return []
    key=names[0]
    fields=[]
    for c in range(len(h)):
        if c in (t,s,key):continue
        title=clean(h[c] or grid[1][c])
        if not h[c]:
            parent=next((clean(h[a-1]) for a,b,d,e in x['merges'] if b==e==1 and a<=c+1<=d),'')
            if parent:title=parent+'的'+title
        if re.search('浓度|面积|强度|功率|声级|负荷|水位|流量|流速|余量|温度',title):
            fields.append((c,title))
    results=[]
    states=set()
    for (i,a),(j,b) in combinations(seq,2):
        if a[t]!=b[t] or a[s]!=b[s] or a[s] in states or a[key]==b[key]:continue
        if any(sum(row[t]==a[t] and row[s]==a[s] and row[key]==k for _,row in seq)!=1 for k in (a[key],b[key])):continue
        deltas=[(c,label,Decimal(a[c])-Decimal(b[c]))for c,label in fields if num(a[c]) and num(b[c])]
        pair=next(((u,v) for u,v in combinations(deltas,2) if u[2]*v[2]<0),None)
        if not pair:continue
        states.add(a[s])
        first,second=pair
        def values(field):
            c,title,_=field
            return f'{title}分别为{a[c]}和{b[c]}'
        text=f'{a[t]}时，{a[key]}与{b[key]}的状态均记为“{a[s]}”，{values(first)}，{values(second)}。'
        if not results:text+='两项指标的排序相反。确定控制工况时应分别核对各指标的评价目的，不能仅凭一项指标选择代表对象。'
        results.append(dict(text=text,method='同一时刻同一状态下分对象对照',
                            rows=[i,j],columns=[c+1 for c in (t,s,key,first[0],second[0])]))
    return results

def transitions(x):
    item=clocks(x)
    if not item:return []
    t,s,seq=item
    if len({r[t] for _,r in seq})!=len(seq):return concurrent(x,t,s,seq)
    h=x['grid'][0]
    directions=[]
    for (i,a),(n,b) in zip(seq,seq[1:]):
        if a[s]==b[s] or i+1!=n:continue
        pairs=[]
        for c in range(len(h)):
            if c in (t,s) or not num(a[c]) or not num(b[c]):continue
            v=clean(h[c] or x['grid'][1][c])
            if not re.search('浓度|面积|强度|功率|声级|负荷|水位|流量|流速|余量|温度',v):continue
            diff=Decimal(b[c])-Decimal(a[c])
            if diff:pairs.append((c,v,diff))
        opposed=next(((c,d)for c in pairs for d in pairs if c[2]*d[2]<0),None)
        if not opposed:continue
        l,r=opposed
        def change(field):
            j,name,diff=field
            return name+'由'+a[j]+('升至' if diff>0 else '降至')+b[j]
        text=f'{a[t]}与{b[t]}两次记录中，{h[s]}状态分别为“{a[s]}”和“{b[s]}”。{change(l)}，{change(r)}。两个指标变化方向相反。相邻时刻只能确定状态发生变化的区间，无法据此确定切换后已持续的时间。'
        directions.append(dict(text=text,method='相邻记录状态切换与反向变化',rows=[i,n],columns=[c+1 for c in (t,s,l[0],r[0])]))
    return directions

def screen_state(r,p):
    times=set()
    for x in p['items']:
        if not clocks(x):continue
        times.add(x['id'])
        extra=transitions(x)
        r['stats'][x['id']].extend(extra)
    if not times:return []
    exclusions=[]
    def check(code,lines,unit=None):
        result=[]
        for para in lines:
            keep=[]
            for line in sentences(para):
                if DURATION.search(line):
                    exclusions.append(dict(code=code,line=line,reason='记录时刻不能确定启停持续时间',unit=unit))
                else:keep.append(line)
            if keep:result.append(''.join(keep))
        lines[:]=result
    chapters=set()
    for g in r['groups']:
        if not set(g['ids']+[v['k']for v in g['links']])&times:continue
        chapters.add(str(g['chapter']))
        for k in g['ids']:
            if k in times:check(g['code'],g['units'][k],k)
        for body in g['parts'].values():check(g['code'],body)
    for c in chapters:
        for body in r['chapters'][c]['parts'].values():check(c,body)
    for body in r['overview']['parts'].values():check('概述与结论',body)
    return exclusions
