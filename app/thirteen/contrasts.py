"""Independent checks at publication, based on original aligned rows, not generated prose."""
from collections import defaultdict
from decimal import Decimal as D
import re
from studio.rows import expanded_rows
from ten.checks import num,fmt
from twelve.analysis import fact
from thirteen.scope import scopes
from thirteen.timecheck import tied_peaks,windows

def aligned(rows):
    h=rows[0]
    if len(h)<3 or h[0] not in ('项目','种群参数','指标','名称','监测指标'):return
    if h[1] not in ('同左','时间','时期','年份','年度'):return
    by=defaultdict(list)
    for i,r in enumerate(rows[1:],2):
        if re.search(r'(?:19|20)\d\d',r[1]):by[r[0]].append((i,r))
    for name,lines in by.items():
        if len(lines)!=2 or not name or len(name)>40:continue
        (i,a),(l,b)=lines
        if a[1]==b[1]:continue
        values=[]
        for j,c in enumerate(h[2:],2):
            if c in ('','同左','总计','合计') or len(c)>24 or not num(a[j]) or not num(b[j]):continue
            values.append((D(b[j])-D(a[j]),j))
        if len(values)<2:continue
        lo=min(values);hi=max(values)
        if lo[0]==hi[0]:continue
        name=re.split(r'[(（]',name)[0]
        msg=f'{name}以{a[1]}为基准对照{b[1]}，按原列单位计算，'
        msg+='，'.join(f'{h[j]}由{a[j]}变为{b[j]}（差额{fmt(d)}）'for d,j in (lo,hi))+'。'
        if lo[0]<0<hi[0]:msg+='两处变化方向相反，局部变化不能由总体方向代替。'
        yield fact('两个时段的分区对照',msg,[i,l],[1,2,lo[1]+1,hi[1]+1])

def season_columns(rows):
    h,u=rows[:2]
    if h[0] not in ('样点','站点','采样点','断面','点位','样本'):return
    for j in range(1,len(h)-1):
        if not h[j] or h[j]=='同左' or h[j+1]!='同左' or not all(re.fullmatch(r'\d{1,2}(?:[-~～]\d{1,2})?月',s)for s in u[j:j+2]):continue
        if u[j]==u[j+1] or j+2<len(h) and h[j+2]=='同左':continue
        data=[(D(r[j+1])-D(r[j]),i,r)for i,r in enumerate(rows[2:],3)
              if r[0] and not re.search('平均|均值|合计|同左|总计',r[0]) and num(r[j]) and num(r[j+1])]
        if len(data)<3 or len(set(r[0]for d,i,r in data))!=len(data):continue
        lo,hi=min(data),max(data)
        if lo[0]>=0 or hi[0]<=0:continue
        text=f'{h[j]}按{u[j]}和{u[j+1]}配对，在可比的{len(data)}个{h[0]}中，增加{sum(d>0 for d,i,r in data)}个，减少{sum(d<0 for d,i,r in data)}个。'
        text+='，'.join(f'{h[0]}{r[0]}由{r[j]}变为{r[j+1]}'for d,i,r in (lo,hi))+'。季节间的变化方向随位置而异。'
        refs=[i for d,i,r in data]
        tail=rows[-1]
        if tail[0] in ('均值','平均','平均值') and all(num(v)for v in tail[j:j+2]):
            x,y=map(D,tail[j:j+2])
            direction='上升' if y>x else '下降' if y<x else '持平'
            text+=f'列示均值分别为{fmt(x)}和{fmt(y)}，后期较前期{direction}。'
            refs.append(len(rows))
        yield fact('分点配对与反向变化',text,refs,[1,j+1,j+2])

def monthly(rows):
    h=rows[0]
    if len(h)!=15 or h[1] not in ('年份','时间','年度'):return
    if h[3:] not in ([f'{s}月'for s in '一 二 三 四 五 六 七 八 九 十 十一 十二'.split()],[str(i)+'月'for i in range(1,13)]):return
    groups=defaultdict(list)
    for i,r in enumerate(rows[1:],2):
        if all(num(v)for v in r[3:]) and re.fullmatch(r'(?:19|20)\d\d年?',r[1]):
            groups[r[0],r[2]].append((i,r))
    for (obj,metric),data in groups.items():
        if len(data)!=2 or not metric or not obj:continue
        (i,a),(l,b)=sorted(data,key=lambda z:z[1][1])
        if a[1]==b[1]:continue
        delta=[(D(b[j])-D(a[j]),j)for j in range(3,15)]
        if min(delta)[0]>=0 or max(delta)[0]<=0:continue
        msg=f'{obj}的{metric}，{b[1]}对比{a[1]}，有{sum(d>0 for d,j in delta)}个月较高，{sum(d<0 for d,j in delta)}个月较低。'
        msg+='，'.join(f'{h[j]}由{a[j]}变为{b[j]}'for d,j in (min(delta),max(delta)))+'。两个年份的月际差异不宜外推为多年趋势。'
        yield fact('逐月同口径配对',msg,[i,l],range(1,16))

def screen_values(rows):
    h,u=rows[:2]
    if h[0]!='监测项目' or '筛选值' not in h[1] or '监测值' not in h[2]:return
    fractions=[]
    for i,row in enumerate(rows[2:],3):
        if not num(row[1]) or D(row[1])<=0:continue
        for j in range(2,len(row)):
            if not u[j] or u[j]=='同左' or h[j] not in (h[2],'同左') or not num(row[j]) or D(row[j])<0:continue
            fractions.append((D(row[j])/D(row[1]),i,j))
    if len(fractions)<2:return
    ratio,i,j=max(fractions)
    r=rows[i-1]
    msg=f'仅对同时列有数值型监测结果和正筛选值的记录作比值核查。{u[j]}的{r[0]}为{r[j]}，对应筛选值{r[1]}，比值为{fmt(ratio)}，在上述记录中处于最高水平。未检出值未按零计入，仍须核对筛选条件与样品属性。'
    yield fact('监测值与同项筛选值配对',msg,[a for v,a,b in fractions],[1,2,*[b+1 for v,a,b in fractions]])

def totals(rows):
    h=rows[0]
    if len(h)<3 or not re.search(r'数量|面积|损失量|损失生物量|容量|用量|排放量',h[-1]):return
    if not any(v in ('合计','总计')for v in rows[-1][:-1]) or not num(rows[-1][-1]):return
    total=D(rows[-1][-1])
    if total<=0:return
    groups=defaultdict(list)
    j=1 if h[0]=='序号' else 0
    data=[(i,r)for i,r in enumerate(rows[1:-1],2) if r!=h]
    partial=[(i,r)for i,r in data if '小计' in r[:-1]]
    if partial:
        if len({r[j] for i,r in partial})!=len(partial) or {r[j]for i,r in data}!={r[j]for i,r in partial}:return
        data=partial
    for i,r in data:
        if not r[j] or len(r[j])>35 or re.search('合计|总计|同左|小计|平均',r[j]) or not num(r[-1]) or D(r[-1])<0:return
        groups[r[j]].append(D(r[-1]))
    if len(groups)<2 or sum(sum(v)for v in groups.values())!=total:return
    vals=sorted((sum(v),obj)for obj,v in groups.items())
    if vals[-2][0]==vals[-1][0]:return
    part,obj=vals[-1]
    msg=f'{h[-1]}按{h[j]}归并，'+('仅计小计行，'if partial else '')+f'分组之和为{fmt(total)}，与合计一致。{obj}列示量最大，为{fmt(part)}，占{100*part/total:.2f}%。'
    yield fact('分区合计与主要贡献',msg,[i for i,r in data]+[len(rows)],[j+1,len(h)])

def complete(p,stats):
    for x in p['items']:
        if x['kind']!='table' or len(x['grid'])<3:continue
        facts=stats[x['id']]
        if any('隔离' in s['method'] for s in facts):continue
        rows=expanded_rows(x)
        tied_peaks(rows,facts)
        for op in (aligned,season_columns,monthly,screen_values,totals,scopes,windows):
            if op==totals and any('小计' in t['method'] for t in facts):continue
            for t in op(rows):
                if t not in facts:facts.append(t)
