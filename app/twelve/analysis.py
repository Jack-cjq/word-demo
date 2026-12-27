"""Dimension-aware comparisons. Keep row/column provenance and the source precision."""
from collections import Counter,defaultdict
from decimal import Decimal as D
import re
from ten.checks import num,fmt,metrics
from ten.evidence import calculate
from ten.polish import direct_read
from eleven.contrast import tests
from eleven.sequence import transitions
from eleven.repair import check_scale
from studio.rows import expanded_rows

def fact(method,text,rows,cols):
    return dict(method=method,text=text.replace('\n',''),rows=sorted(set(rows)),columns=sorted(set(cols)))

def ranked_rows(grid):
    h=grid[0]
    if len(grid)<4:return
    pair=[i for i,v in enumerate(h) if '%' in v and re.search('占比|比例|百分比',v)]
    if len(pair)==1 and pair[0]+1<len(h) and h[pair[0]+1]=='同左':
        a=pair[0];b=a+1
        left,right=grid[1][a:b+1]
        start=2
    elif len(pair)==2:
        a,b=pair
        left,right=[re.split(r'[（(%]',h[i].strip())[0] for i in pair]
        start=1
    else:return
    left,right=[re.sub(r'\s|百分比|占比|比例','',s) for s in (left,right)]
    if not left or not right or left==right or '同左'in (left,right):return
    data=[]
    for i,r in enumerate(grid[start:],start+1):
        if re.search('合计|总计|小计|平均|^注',r[0]):continue
        if not r[0] or len(r[0])>90 or not all(num(r[j]) and 0<=D(r[j])<=100 for j in (a,b)):return
        data.append((re.split(r'\s+[A-Za-z]',r[0])[0],D(r[a]),D(r[b]),i))
    if len(data)<3 or len({z[0]for z in data})!=len(data):return
    return a,b,left,right,data

def rank(grid):
    ready=ranked_rows(grid)
    if not ready:return
    a,b,left,right,data=ready
    rows=[z[3] for z in data]
    def top(col):
        vals=sorted(data,key=lambda z:-z[col])
        return '、'.join(z[0]+f'（{fmt(z[col])}%）' for z in vals if z[col]>=vals[2][col]) if sum(z[col]>=vals[2][col]for z in vals)<=5 else ''
    one,two=top(1),top(2)
    if one and two:
        yield fact('双口径排序与并列值',f'在{len(data)}项可比记录中，按{left}占比取前三位并保留并列项，依次为{one}。按{right}占比采用同一规则，则为{two}。',rows,[1,a+1,b+1])
    pos=[z for z in data if z[2]>z[1]]
    neg=[z for z in data if z[1]>z[2]]
    if pos and neg:
        def detail(z):
            return f'{z[0]}的{left}占比为{fmt(z[1])}%，{right}占比为{fmt(z[2])}%，相差{fmt(abs(z[1]-z[2]))}个百分点'
        text=f'{len(pos)}项的{right}占比高于{left}占比，另有{len(neg)}项相反。前一组中，'+detail(max(pos,key=lambda z:z[2]-z[1]))+'。相反方向上，'+detail(max(neg,key=lambda z:z[1]-z[2]))+'。'
        yield fact('构成差异与反向样本',text,rows,[1,a+1,b+1])

def series(grid):
    h=grid[0]
    for kind,regex in [('年份',r'((?:19|20)\d{2})年(?:[（(].*?[）)])?'),('距离',r'(\d+)m')]:
        cols=[j for j,k in enumerate(h) if re.fullmatch(regex,re.sub(r'\s','',k))]
        if len(cols)<3:continue
        labels=[re.sub(r'\s','',h[j]) for j in cols]
        if len({re.sub(r'^\d+','',v) for v in labels})>1:continue
        axis=[int(re.match(r'\d+',v)[0])for v in labels]
        if sorted(set(axis))!=axis:continue
        found=[]
        for i,r in enumerate(grid[1:],2):
            if not r[0] or len(r[0])>36 or '合计'in r[0]:continue
            values=[(j,D(r[j])) for j in cols if num(r[j])]
            if len(values)<3:continue
            a,b=values[0],values[-1]
            peak=max(values,key=lambda t:t[1]);low=min(values,key=lambda t:t[1])
            if peak[1]==low[1]:continue
            def show(t):return h[t[0]]+'为'+fmt(t[1])
            mid=next((t for t in (peak,low)if t[1]>max(a[1],b[1]) or t[1]<min(a[1],b[1])),None)
            text=f'{r[0]}在{show(a)}，{show(b)}。'
            if mid:text+=f'其中{show(mid)}，超出两端的数值区间，首末差异不能代表沿途变化。'
            found.append((bool(mid),i,text))
        if found:
            best=sorted(found,key=lambda z:not z[0])[:4]
            yield fact('按'+kind+'对照首末与中间观测',''.join(t for _,i,t in best),[i for _,i,t in best],[1]+[j+1 for j in cols])
    if h[2:]==[str(i)+'月'for i in range(1,13)] and '年'in h[1]:
        by=defaultdict(list)
        for i,r in enumerate(grid[1:],2):
            if r[0] and re.fullmatch(r'\d{4}年?',r[1]) and all(re.fullmatch(r'[ⅠⅡⅢⅣⅤⅥ]|劣Ⅴ|[-/—]|',v)for v in r[2:]):
                by[r[0]].append((i,r))
        for obj,items in by.items():
            records=[(i,m,v)for i,r in items for m,v in enumerate(r[2:],1)if 'Ⅰ'<=v<='Ⅵ' or v=='劣Ⅴ']
            if not records:continue
            cnt=Counter(v for i,m,v in records)
            text=f'{obj}在{len(items)}条年度记录中共有{len(records)}个月次标有类别，其中'+'、'.join(f'{v}类{n}个月次' for v,n in sorted(cnt.items()))+'。'
            missing=len(items)*12-len(records)
            if missing:text+=f'另有{missing}个月次无类别值，未纳入统计。'
            yield fact('按点位统计逐月类别频数',text,[i for i,r in items],range(1,15))

def balances(grid):
    h=grid[0]
    def cols(*names):
        return all(h.count(k)==1 for k in names)
    for names,unit in [(('水量（m³/d）','拟回用量（m³/d）','拟外排量（m³/d）'),'m³/d'),
                       (('产生量（t/a）','利用量（t/a）','处置量（t/a）'),'t/a')]:
        if not cols(*names):continue
        a,b,c=map(h.index,names)
        for i,r in enumerate(grid[1:],2):
            if not all(num(r[j])for j in (a,b,c)):continue
            diff=D(r[a])-D(r[b])-D(r[c])
            yield fact('同量纲分项平衡',f'{r[0]}的{names[0]}为{r[a]}，扣除{names[1]}的{r[b]}与{names[2]}的{r[c]}后，差额为{fmt(diff)} {unit}。该差额按列示工况计算，实际去向需与运行计量记录比对。',[i],[1,a+1,b+1,c+1])
    for left,right,unit in [('扰动面积（ha）','拟恢复面积（ha）','公顷'),('夜间叠加声级（dB）','措施后夜间声级（dB）','dB')]:
        if not cols(left,right):continue
        a,b=h.index(left),h.index(right)
        items=[(i,r) for i,r in enumerate(grid[1:],2) if num(r[a]) and num(r[b])]
        if not items:continue
        label='按'+left+'减去'+right+'，'
        txt='，'.join(r[0]+('（'+r[h.index('年份')]+'年）' if '年份'in h else '')+'相差'+fmt(D(r[a])-D(r[b]))+unit for i,r in items[:6])
        yield fact('同对象差额',label+txt+'。'+('面积差须与永久用地和实际恢复边界对照。'if unit=='公顷'else '上述差值仅代表同一预测条件下的方案差异，尚需核对运行期的实测值。'),[i for i,r in items[:6]],[1,a+1,b+1]+([h.index('年份')+1]if '年份'in h else []))
    names=['风量（m³/h）','出口浓度（mg/m³）','排放速率（kg/h）','年运行时间（h）','污染物']
    if cols(*names):
        a,b,c,d,e=map(h.index,names)
        by=defaultdict(list)
        for i,r in enumerate(grid[1:],2):
            if not all(num(r[j])for j in (a,b,c,d)):continue
            if D(r[a])*D(r[b])/1000000!=D(r[c]):
                yield fact('量纲核对差异',r[0]+'风量与浓度之积折算后与速率不一致，需先确认工况和取舍精度。',[i],[1,a+1,b+1,c+1])
                continue
            by[r[e]].append((r[0],D(r[b]),D(r[c])*D(r[d])/1000,i))
        for key,vals in by.items():
            if len(vals)<2 or len({v[0] for v in vals})!=len(vals):continue
            x=max(vals,key=lambda v:v[1]);y=max(vals,key=lambda v:v[2])
            if x[1]>y[1] and x[2]<y[2]:
                yield fact('浓度与年负荷排序反转',f'就{key}而言，{x[0]}与{y[0]}的出口浓度分别为{fmt(x[1])}和{fmt(y[1])} mg/m³。风量与浓度折算的速率同列示值一致。按各自年运行小时数折算，年排放量分别为{fmt(x[2])}和{fmt(y[2])}吨。浓度较低的{y[0]}年负荷反而较高，应分别核对采样工况与全年运行台账。',[x[3],y[3]],[1]+[j+1 for j in (a,b,c,d,e)])

def analyze(x):
    if x['kind']=='chart':return metrics(x)
    grid=expanded_rows(x)
    data=tests(x)
    if any('隔离' in t['method'] for t in data):return data
    ranked=list(rank(grid))
    other=calculate(x)+metrics(x)+direct_read(x)+transitions(x)+check_scale(x)
    if ranked:
        data=[v for v in data if '排序'not in v['method']]
        other=[v for v in other if '排序'not in v['method']]
    from twelve.patterns import patterns
    out=[]
    for t in ranked+data+list(balances(grid))+list(series(grid))+list(patterns(grid))+other:
        if t['text'] not in {v['text'] for v in out}:out.append(t)
    return out
