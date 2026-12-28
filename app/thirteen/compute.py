"""Typed, source-addressable contrasts. Arithmetic stays outside the language model."""
import re
from collections import defaultdict
from decimal import Decimal as D
from studio.rows import expanded_rows
from ten.checks import fmt,num
from twelve.analysis import fact
from twelve.details import supplement

def plans(rows):
    # Multiple alternatives with paired count/quantity columns. Section totals are not additive.
    if len(rows)<4:return
    starts=[j for j,t in enumerate(rows[0]) if '方案' in t and '变化' not in t]
    if len(starts)<2:return
    a,b=starts[-2:]
    if b+1>=len(rows[0]) or a+1>=b:return
    if rows[1][a:a+2]!=rows[1][b:b+2] or not re.search('条|处|数量|个数',rows[1][a]):return
    base,option=[re.split('[（(]',rows[0][j])[0] for j in (a,b)]
    if not base or not option or base==option:return
    section=''
    for i,row in enumerate(rows[2:],3):
        if row[0] and all(v in ('','同左') for v in row[1:]):
            section=row[0].split('-')[-1]
            continue
        if not all(num(row[j]) for j in (a,a+1,b,b+1)):continue
        label=''.join(v for v in row[:starts[0]] if v!='同左').replace(' ','')
        if not label or len(label)>40:continue
        u=rows[1][a+1]
        if '米' in u and '万方' in u:
            if re.search('疏浚|开挖|清除|填方',label):u='万立方米'
            elif re.search('护|坝|堤|岸',label):u='米'
            else:continue
        c,d=D(row[b])-D(row[a]),D(row[b+1])-D(row[a+1])
        if not c and not d:continue
        change='增加' if d>0 else '减少' if d<0 else '变化'
        delta=f'{change}{fmt(abs(d))}{u}'
        if D(row[a+1])>0 and d:
            delta+=f'（相对变化率{100*d/D(row[a+1]):+.2f}%）'
        text=f'{section}{label}，由{base}调整至{option}，数量从{row[a]}变为{row[b]}，工程量从{row[a+1]}{u}变为{row[b+1]}{u}，{delta}。'
        if c*d<0:text+='数量和工程量变化方向相反，需按作业位置对照新增和取消的范围，再判断局部扰动。'
        cols=[1,a+1,a+2,b+1,b+2]
        if b+5<len(row) and '变化' in rows[1][b+4] and '方案二' in rows[1][b+4] and '方案二' in rows[0][a]:
            cols.extend([b+5,b+6])
            if num(row[b+4]) and num(row[b+5]) and (D(row[b+4]),D(row[b+5]))!=(c,d):
                text+='列示变化量与两方案相减结果不一致，须查设计变更清单。'
        yield fact('数量与规模反向变化' if c*d<0 else '同范围方案差额',text,[i],cols)

def rates(rows):
    if rows[0][0] not in ('年份','年度','时间','年'):return
    data=[(i,r) for i,r in enumerate(rows,1) if re.fullmatch(r'(19|20)\d\d年?',r[0])]
    years=[int(r[0][:4]) for i,r in data]
    if len(years)<3 or sorted(set(years))!=years or len(years)>15:return
    gaps=[b-a for a,b in zip(years,years[1:])]
    if len(set(gaps))<2:return
    for j,name in enumerate(rows[0][1:],1):
        if not name or name=='同左' or not all(num(r[j]) for i,r in data):continue
        vals=[D(r[j]) for i,r in data]
        changes=[(b-a)/n for a,b,n in zip(vals,vals[1:],gaps)]
        if len(set(changes))==1:continue
        text=f'{name}在{years[0]}年至{years[-1]}年由{fmt(vals[0])}变为{fmt(vals[-1])}。'
        text+='各相邻代表年间的年均增量按实际间隔年数折算，'+ '、'.join(
            f'{a}至{b}年为{fmt(d)}' for a,b,d in zip(years,years[1:],changes))+'，不宜按固定增量外推。'
        yield fact('非等距年度变化率',text,[i for i,r in data],[1,j+1])
        break

def simultaneous(rows):
    h=rows[0]
    a=next((j for j,t in enumerate(h)if '最低' in t and '水位' in t),None)
    b=next((j for j,t in enumerate(h)if '施工水位' in t),None)
    if None in (a,b) or len(rows)<3:return
    if not all(num(row[j]) for j in [a,b] for row in rows[1:]):return
    if not all(re.search('[（(]m[)）]',h[j]) for j in (a,b)):return
    diffs=[D(row[b])-D(row[a]) for row in rows[1:]]
    if len(set(diffs))==1:
        text=f'逐处以施工水位减去{h[a].split("（")[0]}，{len(diffs)}处差值均为{fmt(diffs[0])}米。相同的高程差不代表相同的作业窗口，须逐处核对水位历时与工序要求。'
        yield fact('逐点配对高程差',text,range(2,len(rows)+1),[1,a+1,b+1])

def periods(rows):
    # Reset station and dates on a new survey block.
    section=anchor=''
    axes=[]
    for i,r in enumerate(rows,1):
        if not r[0]:continue
        if all(v in ('同左','') for v in r[1:]) and '监测' in r[0]:
            section=r[0]
            axes=[]
            continue
        if '昼间' in r and '夜间' in r and section:
            axes=r
            anchor=r[0]
            continue
        if not axes or not all(num(v) for v in r[1:]):continue
        loc=anchor if r[0]=='同左' else r[0]
        parts=[]
        for t in ('昼间','夜间'):
            vals=[D(v) for v,h in zip(r,axes) if h==t]
            parts.append(f'{t}为{fmt(min(vals))}至{fmt(max(vals))}')
        yield fact('按监测批次分别核对昼夜',section+'，'+loc+'的声级按表列单位，'+'，'.join(parts)+'。',[i],range(1,len(r)+1))

def observations(rows):
    if 'Sij' not in rows[3] or '项目' not in rows[0]:return
    pos=rows[0].index('项目')
    if not pos:return
    # Compare within a single observed indicator, never mix ND, Sij or a threshold.
    for j,h in enumerate(rows[0][pos+1:],pos+1):
        if not h or h=='同左':continue
        by=defaultdict(list)
        for i,row in enumerate(rows,1):
            if not re.fullmatch(r'监测值\d*',row[pos]) or not num(row[j]):continue
            name=''.join(v for v in row[:pos] if v!='同左')
            if name:by[name].append((D(row[j]),i))
        pairs=[(max(items)[0]-min(items)[0],k,min(items),max(items)) for k,items in by.items() if len(items)>1]
        if len(pairs)<2:continue
        gap,obj,(lo,a),(hi,b)=max(pairs)
        if not gap:continue
        msg=f'{h}按采样位置归并，在有多次可读数值的{len(pairs)}组中，{obj}的组内极差为{fmt(gap)}，下端为{fmt(lo)}，上端为{fmt(hi)}，属极差最大的一组。'
        yield fact('同一位置重复观测极差',msg,[i for seq in by.values() for v,i in seq],[*range(1,pos+2),j+1])

def seasonal(rows):
    if rows[0][0] not in ('样点','采样点','断面','站点','点位','分区','监测点'):return
    for j in range(2,len(rows[0])):
        if rows[0][j]!='合计' and rows[1][j]!='合计':continue
        grouped=defaultdict(dict)
        for i,row in enumerate(rows[1:],2):
            if not re.fullmatch(r'\d{1,2}月',row[1]) or not num(row[j]) or not row[0] or re.search('平均|总计|汇总|合计',row[0]):continue
            if row[1] in grouped[row[0]]:return
            grouped[row[0]][row[1]]=(D(row[j]),i)
        months=sorted({m for z in grouped.values() for m in z},key=lambda s:int(s[:-1]))
        if len(months)<2:continue
        # Require a unique month pair for each within-site comparison.
        pairs_by_month=defaultdict(list)
        for key,v in grouped.items():
            if len(v)!=2:continue
            a,b=sorted(v,key=lambda m:int(m[:-1]))
            pairs_by_month[a,b].append((v[b][0]-v[a][0],key,v[a],v[b]))
        for (a,b),pairs in pairs_by_month.items():
            yield from summarize_pairs(rows,j,a,b,pairs)

def summarize_pairs(rows,j,a,b,pairs):
    if len(pairs)<2:return
    title=next((v for v in reversed(rows[0][:j+1]) if v!='同左'),'')
    msg=f'{title}按{a}和{b}配对，{len(pairs)}处有两期数值，后期较前期增加的有{sum(z[0]>0 for z in pairs)}处，减少的有{sum(z[0]<0 for z in pairs)}处。'
    for delta,key,(x,_),(y,_) in [min(pairs),max(pairs)]:
        msg+=f'{rows[0][0]}{key}从{fmt(x)}变为{fmt(y)}。'
    if min(pairs)[0]<0<max(pairs)[0]:msg+='各点变化方向不同，不能由单点推及整个调查范围。'
    yield fact('按对象核对两期变化方向',msg,[i for d,k,x,y in pairs for v,i in (x,y)],[1,2,j+1])

def distribution(rows,meta):
    # Comparable named objects and a single metric with explicit units.
    if len(rows)<3 or '同左' in rows[0] or rows[0][0]==rows[1][0] or meta['header']!=1 or set(meta['domains'])&{'风险','规范'}:return
    if not re.search('点位|敏感点|名称|站名|路段|位置|设备|分区|区域|河段|断面|采样点|排放口|对象',rows[0][0]):return
    if any(not r[0] or len(r[0])>24 or re.search('平均|合计|总计|小计|标准|限值|同左',r[0])for r in rows[1:]):return
    if len(set(r[0] for r in rows[1:]))!=len(rows)-1:return
    for col in meta['columns']:
        j=col['column']-1
        if not j or col['role']!='量值' or not col['unit'] or col['numeric']!=len(rows)-1:continue
        if re.search('序号|编号|年份|时间|坐标|日期|经度|纬度',col['name']):continue
        values=sorted((D(r[j]),i,r[0])for i,r in enumerate(rows[1:],2))
        lo,hi=values[0],values[-1]
        if lo[0]==hi[0]:continue
        txt=f'{col["name"]}按列示对象比较，{lo[2]}为{fmt(lo[0])}，{hi[2]}为{fmt(hi[0])}，二者相差{fmt(hi[0]-lo[0])}。'
        if len(values)>=5:
            mid=len(values)//2
            med=(values[mid][0]+values[(len(values)-1)//2][0])/2
            txt+=f'按各对象等权排列，中位数为{fmt(med)}。'
        yield fact('同列分布与对象差异',txt,range(2,len(rows)+1),[1,j+1])

def enrich(p,stats,types):
    supplement(p,stats)
    for x in p['items']:
        if x['kind']!='table':continue
        k=x['id']
        if any('隔离' in t['method'] for t in stats[k]):continue
        rows=expanded_rows(x)
        if len(rows)<2:continue
        more=[*plans(rows),*rates(rows),*simultaneous(rows),*seasonal(rows)]
        if '声环境' in types[k]['domains']:more.extend(periods(rows))
        if len(rows)>3:more.extend(observations(rows))
        if not stats[k] and not more:more.extend(distribution(rows,types[k]))
        for t in more:
            if t not in stats[k]:stats[k].append(t)
