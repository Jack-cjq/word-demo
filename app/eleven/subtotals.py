"""Audit each classification separately, preserving missing cells and source coordinates."""
import re
from decimal import Decimal
from ten.checks import num,fmt


def price_checks(x):
    """Separate item-level prices from summary rows in hierarchical estimates."""
    grid=x['grid']
    if len(grid)<3:return []
    head=[re.sub(r'\s+','',v) for v in grid[0]]
    if head.count('数量')!=1:return []
    labels=[v+(grid[1][j] if re.fullmatch(r'[（(](?:万)?元[）)]',grid[1][j]) else '') for j,v in enumerate(head)]
    def columns(pattern):
        return [(j,m[1]) for j,v in enumerate(labels) if (m:=re.fullmatch(pattern+r'[（(](万元|元)[）)]',v))]
    price=columns('单价')
    cost=columns('(?:合价|总价|投资|金额|费用)')
    if len(price)!=1 or len(cost)!=1 or price[0][1]!=cost[0][1]:return []
    a=head.index('数量')
    b,unit=price[0]
    c=cost[0][0]
    ok=[];diff=[]
    for n,row in enumerate(grid[1:],2):
        if not all(num(row[j]) for j in (a,b,c)):continue
        value=Decimal(row[a])*Decimal(row[b])
        if value==Decimal(row[c]):ok.append(n)
        else:diff.append((n,value))
    results=[]
    if ok or diff:
        text=f'按列示精度复算数量、单价和金额均有列值的{len(ok)+len(diff)}行。'
        if ok:text+=f'其中{len(ok)}行的乘积与所列金额一致。'
        if diff:
            n,v=diff[0]
            row=grid[n-1]
            text+=f'有{len(diff)}行存在差异。第{n}行数量为{row[a]}，单价为{row[b]}{unit}，乘积为{fmt(v)}{unit}，列示金额为{row[c]}{unit}。需核实计价单位、数量基数及单价取舍。'
        results.append(dict(method='数量乘同币种单价，逐行对照金额',text=text,
                            rows=sorted(ok+[i for i,_ in diff]),columns=[a+1,b+1,c+1]))
    def label(row):
        return ''.join(row[:min(a,b,c)]).strip()
    if len(grid)>=4 and '合计' in label(grid[-3]) and '预备费' in label(grid[-2]) and re.search('合计|总计|总投资',label(grid[-1])):
        if not all(num(row[c]) for row in grid[-3:]):return results
        subtotal,reserve,total=[Decimal(row[c])for row in grid[-3:]]
        delta=subtotal+reserve-total
        note=f'差额为{fmt(abs(delta))}{unit}，应核对预备费基数与列支范围。' if delta else '与末行合计一致。'
        text=f'{label(grid[-3])}为{fmt(subtotal)}{unit}，加上{label(grid[-2])}{fmt(reserve)}{unit}后为{fmt(subtotal+reserve)}{unit}，'+note+'核对投资时应将分部金额与其下的项目明细分开，避免重复加总。'
        results.append(dict(method='分部合计加预备费对照末行金额',text=text,
                            rows=list(range(len(grid)-2,len(grid)+1)),columns=[1,c+1]))
    return results


def reconcile_rates(x):
    """Check compatible volume and mass rates only at the precision supplied."""
    header,*rows=x['grid']
    if any(not row[0] or re.search('小计|总计|合计|平均|汇总',row[0]) for row in rows):return []
    if len(set(row[0] for row in rows))!=len(rows):return []
    labels=[re.sub(r'\s+','',v).replace('³','3').replace('（','(').replace('）',')') for v in header]
    out=[]
    for keys,kind in [
        ((r'(?:风量|排气量|废气量)\(m3/h\)',r'(?:出口|排放)浓度\(mg/m3\)',r'排放速率\(kg/h\)'),'mass'),
        ((r'(?:水量|废水量|产生水量)\(m3/d\)',r'拟回用量\(m3/d\)',r'拟外排量\(m3/d\)'),'water')]:
        cols=[[i for i,v in enumerate(labels) if re.fullmatch(pattern,v)] for pattern in keys]
        if not all(len(group)==1 for group in cols):continue
        pos=[group[0] for group in cols]
        if not rows or not all(num(r[j]) and Decimal(r[j])>=0 for r in rows for j in pos):continue
        values=[[Decimal(row[j]) for j in pos] for row in rows]
        if kind=='mass':
            name='出口浓度乘气量并将毫克换算为千克'
            mismatch=[i for i,(flow,c,rate) in enumerate(values) if flow*c/1000000!=rate]
            text=f'按气量与出口浓度相乘并换算单位，所列{len(rows)}项排放速率均与折算结果相符。仍须核实气量与浓度是否采用相同的温度、压力及干湿基准。'
        else:
            name='逐行对照水量与拟回用量、拟外排量之和'
            mismatch=[i for i,(water,reuse,discharge) in enumerate(values) if water!=reuse+discharge]
            a,b,c=[fmt(sum(col)) for col in zip(*values)]
            text=f'分项水量合计为{a}m³/d，其中拟回用{b}m³/d、拟外排{c}m³/d。各项水量与两种去向之和相符。回用中断时还需核对调蓄能力及接纳条件，不能将原定回用量直接计入实际外排量。'
        if mismatch:
            text=f'{name}时，有{len(mismatch)}项按列示精度计算不一致。应先核实“{rows[mismatch[0]][0]}”的取值、统计边界及舍入精度。'
        out.append(dict(method=name,text=text,rows=list(range(2,len(rows)+2)),columns=[j+1 for j in pos]))
    return out


def check_groups(x):
    grid=x['grid']
    if len(grid)<4:return []
    header,labels=grid[:2]
    totals=[i for i,h in enumerate(header) if h.endswith('总数')]
    if len(totals)!=1:return []
    j=totals[0]
    ranges=[(a-1,b) for a,top,b,bottom in x.get('merges',[])
            if top==bottom==1 and b>a and a>j+1 and header[a-1]]
    if not ranges or j<1:return []
    out=[]
    for start,end in ranges:
        tags=labels[start:end]
        if not all(tags) or any(re.search('其中|比例|占比|[%％]|合计|小计',t) for t in tags):continue
        matched=[];different=[];missing=[];section=''
        for n,row in enumerate(grid[2:],3):
            if row[0] and not any(row[1:]):
                section=row[0]
                continue
            if not num(row[j]) or not row[0] or re.search('合计|总计|小计',row[0]):continue
            if not all(num(v) for v in row[start:end]):
                missing.append(n)
                continue
            total=sum(Decimal(v) for v in row[start:end])
            if total==Decimal(row[j]):
                matched.append(n)
            else:
                name='、'.join(v for v in [section,*row[:j]] if v)
                different.append((n,name,total,row[j]))
        if len(matched)+len(different)<2:continue
        rows=sorted(matched+missing+[v[0] for v in different])
        parts=[f'按“{header[start]}”下的{len(tags)}个分项逐行相加，'
               f'有{len(matched)}行与“{header[j]}”一致']
        if different:
            _,name,value,given=different[0]
            parts.append(f'，{len(different)}行数值不同。例如{name}的分项和为{fmt(value)}，总数栏列为{given}。'
                         '应核实分类是否互斥、统计对象是否相同，再确定构成比例。')
        else:parts.append('。')
        if missing:parts.append(f'另有{len(missing)}行分项不全，未按零值计入。')
        out.append(dict(method='多层表头分组对照总数',text=''.join(parts),rows=rows,
                        columns=[j+1,*range(start+1,end+1)]))
    return out
