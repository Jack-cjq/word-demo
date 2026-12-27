"""Group within a measurement protocol. Never mix ordinary rows with indices or totals."""
from collections import defaultdict
from decimal import Decimal as D
import re
from ten.checks import num,fmt
from twelve.analysis import fact

def measurements(g):
    h=g[0]
    if '项目'not in h:return
    a=h.index('项目')
    if not a:return
    values=[(i,r)for i,r in enumerate(g[1:],2)if re.fullmatch(r'监测值\d*',r[a])]
    if not values:return
    def address(row):
        return ''.join(v for v in row[:a] if v!='同左')+'的'+row[a]
    for c in range(a+1,len(h)):
        obs=[(D(r[c]),i,r)for i,r in values if num(r[c])]
        if len(obs)<3 or not h[c] or h[c]=='同左':continue
        low,high=min(obs),max(obs)
        if low[0]==high[0]:continue
        msg=f'{h[c]}有{len(obs)}个可直接比较的数值。{address(low[2])}为{low[2][c]}，{address(high[2])}为{high[2][c]}，分别为这些观测的下、上端值。'
        if len(obs)<len(values):msg+=f'另有{len(values)-len(obs)}个空白或带标记的观测未参与排序。'
        indices=[(D(r[c]),i,r)for i,r in enumerate(g[1:],2) if r[a]=='Sij' and num(r[c])]
        if indices:
            z=max(indices)
            msg+=f'单列的Sij中，{address(z[2])}为{z[2][c]}，处于该指标指数列的最高值。'
        yield fact('同一指标内分开观测值与评价指数',msg,[i for _,i,r in obs+indices],[*range(1,a+2),c+1])

def scenarios(g):
    h=g[0]
    if '年份'not in h or '总量'not in h:return
    y=h.index('年份');c=h.index('总量')
    if not y or c<=y+1:return
    lookup=defaultdict(dict)
    for i,r in enumerate(g[1:],2):
        if not num(r[c]) or not re.fullmatch(r'\d{4}年?',r[y]):continue
        k=(r[0],r[y]);v=r[y+1]
        if v in lookup[k]:return
        lookup[k][v]=(i,D(r[c]))
    for (place,t),cases in lookup.items():
        if set(cases)!={'有工程','无工程'}:continue
        (i,a),(j,b)=cases['有工程'],cases['无工程']
        msg=f'{place}在{t.removesuffix("年")}年有工程情景下总量列为{fmt(a)}，无工程情景为{fmt(b)}。两者按同年、同范围相减为{fmt(a-b)}（按原表单位）。'
        if b>0:msg+=f'以无工程情景为基数，差额约占{(a-b)*100/b:.2f}%，区别于相邻年份的增长率。'
        yield fact('同年有无工程情景的净差',msg,[i,j],[1,y+1,y+2,c+1])

def ledger(g):
    h=g[0]
    for c,title in enumerate(h[:-2]):
        if not title.endswith('总数') or h[c+2]!='同左' or len(g)<3:continue
        cols=[c+1]
        while cols[-1]+1<len(h) and h[cols[-1]+1]=='同左':cols.append(cols[-1]+1)
        if not all(g[1][j] and g[1][j]!='同左' for j in cols):continue
        context=''
        for i,r in enumerate(g[2:],3):
            if r[0] and set(r[1:])=={'同左'}:context=r[0]
            if not re.fullmatch(r'\d{4}年?',r[0]) or not all(num(r[j])for j in [c,*cols]):continue
            total=sum(D(r[j])for j in cols)
            if total==D(r[c]):continue
            detail='、'.join(g[1][j]+'为'+r[j]for j in cols)
            yield fact('总数与同一表头的分项差异',f'{context}{r[0]}所列{title}为{r[c]}。按{h[c+1]}分列，{detail}，合计{fmt(total)}，与总数不符。须核对分组口径与缺项，不以分项直接替换总数。',[i],[1,c+1]+[j+1 for j in cols])

def peaks(g):
    if len(g)<4 or '时刻'not in g[0][0]:return
    a=next((j for j,s in enumerate(g[0])if '最大浓度'in s),None)
    b=next((j for j,s in enumerate(g[1])if '面积'in s),None)
    if not a or not b or b<=a:return
    area=next((s for s in reversed(g[0][a+1:b+1]) if s not in ('同左','')),'')+g[1][b]
    series=defaultdict(list)
    for i,r in enumerate(g[2:],3):
        if r[1] not in ('开','停') or not r[0]:continue
        obj=''.join(s for s in r[2:a] if s!='同左')
        series[obj].append((i,r))
    for obj,entries in series.items():
        if len(entries)<3 or len({r[0] for i,r in entries})!=len(entries):continue
        def high(c):
            sub=[(D(r[c]),i,r)for i,r in entries if num(r[c])]
            if len(sub)>1:return max(sub)
        x,y=high(a),high(b)
        if not x or not y:continue
        text=f'{obj}所列时刻中，按有效数值比较，{g[0][a]}的峰值为{x[2][a]}，见于{x[2][0]}（{x[2][1]}）。{area}的峰值为{y[2][b]}，见于{y[2][0]}（{y[2][1]}）。'
        if x[1]!=y[1]:text+='浓度与范围的峰值时刻不同，受体暴露分析应分别检查这两个时刻的空间分布。'
        yield fact('按作业对象定位浓度与面积峰值',text,[i for i,r in entries],range(1,b+2))

def matrix(g):
    if len(g)<3 or not any('●' in r for r in g[1:]):return
    for i,r in enumerate(g[1:],2):
        if not r[0] or not all(v in ('','●') for v in r[1:]) or '●'not in r:continue
        cols=[j for j,x in enumerate(r)if x=='●']
        label='、'.join(g[0][j] for j in cols)
        yield fact('逐点核对监测标记',f'{r[0]}列有{len(cols)}项监测标记，涉及{label}。',[i],[1]+[j+1 for j in cols])

def patterns(g):
    for rule in (measurements,scenarios,ledger,peaks,matrix):
        yield from rule(g)
