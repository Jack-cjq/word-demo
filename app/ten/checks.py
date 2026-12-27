"""Reproducible engineering calculations with input coordinates. No model arithmetic."""
import re
from decimal import Decimal as D
from studio.rows import expanded_rows
from ten.evidence import display

def num(v):
    return bool(re.fullmatch(r'[+-]?\d{1,12}(?:\.\d{1,22})?',v.strip()))

def fmt(v):
    return display(round(v,5)) if abs(v)>=D('0.00001') else display(v)

def metrics(x):
    grid=expanded_rows(x)
    h=grid[0]
    if not h or len(grid)<2:return []
    out=[]
    def emit(line,method,rows,cols):
        out.append(dict(text=line.replace('\n',''),method=method,rows=rows,columns=cols))
    if x['kind']=='chart':
        for j,name in enumerate(h[1:],1):
            vals=[(D(row[j]),i,row[0]) for i,row in enumerate(grid[1:],2) if num(row[j]) and row[0]]
            if len(vals)<2:continue
            a,b=min(vals),max(vals)
            if a[0]==b[0]:continue
            emit(f"“{name}”序列的{len(vals)}个有效记录中，{a[2]}取值约为{fmt(a[0])}，{b[2]}取值约为{fmt(b[0])}，分别对应最小值和最大值。",'图列非空数值极差定位',[a[1],b[1]],[1,j+1])
        return out
    audit_table(x,grid,h,emit)
    if len(h)==13 and grid[1][1:]==[str(i)+'月'for i in range(1,13)] and all(v in (h[1],'同左') for v in h[1:]) and h[1]:
        series=[]
        for i,row in enumerate(grid[2:],3):
            if not row[0] or not all(num(v) for v in row[1:]) or re.search('总计|平均|合计',row[0]):continue
            vals=list(map(D,row[1:]));a,b=min(vals),max(vals)
            series.append((b-a,i,row[0],a,b,'、'.join(grid[1][j+1] for j,v in enumerate(vals)if v==a)))
        if series and max(series)[0]:
            v,i,obj,a,b,months=max(series)
            emit(f'在有完整逐月数据的{len(series)}项记录中，{obj}的{h[1]}年内极差最大，为{fmt(v)}。{months}取最低值{fmt(a)}，全年最高值为{fmt(b)}。','逐行月极差后比较',[s[1] for s in series],list(range(1,14)))
    specs=[
        (r'排放速率[（(]kg/h[）)]',r'年运行时间[（(]h[）)]',D('.001'),'按各排放口所列速率和运行时数折算，年排放量合计约为','吨','速率乘时长，再除以1000'),
        (r'装机容量[（(]MW[）)]',r'年等效(?:利用)?小时[（(]h[）)]',D(1),'按各单元容量和等效小时折算，年发电量合计约为','兆瓦时','装机容量乘年等效小时'),
        (r'长度[（(]km[）)]',r'路基宽度[（(]m[）)]',D('.1'),'各段按等宽矩形近似，路基水平投影面积合计约为','公顷，未计边坡与附属用地','长度乘宽度并换算公顷')]
    rows=grid[1:]
    if any(not row[0] or re.search(r'计|总量|平均|汇总',row[0]) for row in rows) or len({row[0] for row in rows})!=len(rows):return out
    for left,right,scale,lead,unit,method in specs:
        cols=[[i for i,v in enumerate(h) if re.fullmatch(pat,v.strip(),re.I)]for pat in (left,right)]
        if not all(len(v)==1 for v in cols):continue
        a,b=[v[0] for v in cols]
        if not all(num(row[j]) and D(row[j])>=0 for row in rows for j in (a,b)):continue
        value=sum(D(row[a])*D(row[b])*scale for row in rows)
        emit(lead+fmt(value)+unit+'。',method,list(range(2,len(grid)+1)),[a+1,b+1])
    return out

def audit_table(x,grid,h,emit):
    # Signed differences across synchronized monthly series.
    if '月份' in h[0] and len(h)>=13 and [v.rstrip('月') for v in h[1:13]]==list(map(str,range(1,13))):
        for prefix,target in [('天然','下泄'),('治理前','治理后'),('现状','预测')]:
            base=next((i for i,r in enumerate(grid) if r[0].startswith(prefix) and '-' not in r[0]),None)
            if not base:continue
            after=next((i for i,r in enumerate(grid) if r[0]==target+grid[base][0][len(prefix):]),None)
            if not after or not all(num(grid[i][j]) for i in (base,after) for j in range(1,13)):continue
            delta=[D(grid[after][j])-D(grid[base][j]) for j in range(1,13)]
            unit='℃' if '水温'in grid[base][0] and '℃'in x['title'] else ''
            v=max(map(abs,delta))
            if not v:continue
            j=next(i+1 for i,d in enumerate(delta)if abs(d)==v)
            emit(f'按各月列示精度计算，{grid[after][0]}相对{grid[base][0]}有{sum(d>0 for d in delta)}个月偏高、{sum(d<0 for d in delta)}个月偏低。绝对差最大值见于{j}月，分别为{grid[after][j]}{unit}和{grid[base][j]}{unit}，相差{fmt(v)}{unit}。月值取舍可能影响差值末位。','逐月相减，统计差值符号和绝对最大值',[base+1,after+1],list(range(2,14)))
    # Sums from unexpanded rows: do not count a vertically merged amount twice.
    raw=x['grid']
    for j,name in enumerate(h):
        if not re.search('投资|金额|费用|造价',name) or j==0:continue
        if not re.fullmatch(r'合计|总计',re.sub(r'\s+','',raw[-1][0])) or not num(raw[-1][j]):continue
        if any(re.search('合计|小计|总计',r[0]) for r in raw[1:-1]):continue
        vals=[(i,D(row[j]))for i,row in enumerate(raw[1:-1],2) if num(row[j])]
        if len(vals)<2:continue
        listed=D(raw[-1][j]);value=sum(v for i,v in vals)
        unit='万元'if '万元' in x['title']+name else ''
        diff=abs(listed-value)
        msg=f'与合计栏的{fmt(listed)}{unit}相差{fmt(diff)}{unit}，应复查计列范围、分期及取舍精度。' if diff else '与合计栏数值一致。'
        emit(f'{name}列共有{len(vals)}项明列数值，按原格各计一次，空白与符号不折算。分项加总为{fmt(value)}{unit}，'+msg,'金额逐格加总对照总计',[i for i,v in vals]+[len(raw)],[j+1])
    if len(grid)>=4 and any('比例' in s for s in grid[1]):
        end=next((i for i,row in enumerate(grid) if '小计' in row[0]),0)
        if end>2:
            for j,label in enumerate(grid[1]):
                if '长度' not in label or not all(num(r[j])for r in grid[2:end+1]):continue
                value=sum(D(r[j]) for r in grid[2:end]);stated=D(grid[end][j])
                if value==stated:continue
                label1=next((v for v in reversed(h[:j+1]) if v and v!='同左'),'')
                unit='km' if 'km'in label1 else ''
                emit(f'{label}按小计前的{end-2}条分项记录相加为{fmt(value)}{unit}，小计列示{fmt(stated)}{unit}，两者相差{fmt(abs(value-stated))}{unit}。计算占比前应复核范围重叠与里程口径。','长度分项对照小计',list(range(3,end+2)),[j+1])
    if len(grid)>3 and '时刻' in h and any('浓度' in v for v in h):
        t=h.index('时刻');a=next((i for i,v in enumerate(h)if '浓度'in v),None)
        b=next((i for i,v in enumerate(grid[1])if '面积'in v),None)
        if a and b and all(num(r[j])for r in grid[2:]for j in (a,b)):
            i,j=[max(range(2,len(grid)),key=lambda n:D(grid[n][k]))for k in (a,b)]
            if i!=j:
                emit(f"在所列时刻中，{h[a].strip()}的最大值为{grid[i][a]}，对应{grid[i][t]}。{grid[1][b]}的最大值为{grid[j][b]}，对应{grid[j][t]}。峰值浓度与影响面积出现的时刻不同，二者分别反映局部强度与空间范围。",'同工况下分别定位浓度与面积峰值',list(range(3,len(grid)+1)),[t+1,a+1,b+1])
    distances=[j for j,v in enumerate(h) if re.fullmatch(r'\d+(?:\.\d+)?m',v)]
    if len(distances)>=3 and re.search('声|噪',x['title']) and 'db' in x['title'].lower():
        a,b=distances[0],distances[-1]
        if D(h[a][:-1])>=D(h[b][:-1]):return
        records=[(D(r[a])-D(r[b]),i)for i,r in enumerate(grid[1:],2)if num(r[a]) and num(r[b])]
        if records and min(records)[0]>0:
            lo,hi=min(records)[0],max(records)[0]
            span=fmt(lo)+'至'+fmt(hi) if hi!=lo else fmt(lo)
            emit(f'同一行对照{h[a]}与{h[b]}两处的预测声级，{len(records)}组有效记录的远点值均较近点低，差值为{span}dB。该差值反映预测距离的变化，不能直接作为治理设施的降噪量。','同一声源组合下远近距离的预测声级差',[i for d,i in records],[a+1,b+1])
