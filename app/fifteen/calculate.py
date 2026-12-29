"""Exact sign, comparison bounds and scenario-specific calculations on typed headers."""
from decimal import Decimal as D
from collections import defaultdict
import re
from studio.rows import expanded_rows
from ten.checks import num

TIME=re.compile(r'^(≥|≤|>|<|>=|<=)?\s*(?:(\d+)(?:h|小时))?(?:(\d+)(?:min|分钟|分))?$')
def minute(value):
    m=TIME.fullmatch(value.strip())
    if not m or not(m[2] or m[3]):return
    return (m[1] or '=',int(m[2] or 0)*60+int(m[3] or 0))

def times(x):
    a=expanded_rows(x)
    if not a:return
    for j,col in enumerate(a[0]):
        if not re.search('轨迹|历时|到达时间|时间轨迹|时刻|时间（',col):continue
        for i,row in enumerate(a[1:],2):
            pair=minute(row[j])
            if not pair or not row[0]:continue
            sign,t=pair
            yield dict(k=x['id'],rows=[i],columns=[1,j+1],subject=row[0],value=row[j],sign=sign,
                       minutes=t,detail=row[-1][:150],axis=col)

def result(method,rows,columns,text,formula):
    return dict(method=method,rows=rows,columns=columns,text=text,formula=formula)

def paired(grid):
    header=grid[0]
    if header.count('扰动面积（ha）')!=1 or header.count('拟恢复面积（ha）')!=1:return
    a,b=header.index('扰动面积（ha）'),header.index('拟恢复面积（ha）')
    for i,row in enumerate(grid[1:],2):
        if not (row[0] and num(row[a]) and num(row[b])):continue
        delta=D(row[a])-D(row[b])
        yield result('扰动与计划恢复边界',[i],[1,a+1,b+1],
              f'{row[0]}扰动面积减拟恢复面积为{delta}公顷，差额的用途须与用地边界核对。','扰动面积 − 拟恢复面积')

def loads(grid):
    a=grid[0]
    fields=['装机容量（MW）','年等效小时（h）']
    if not all(a.count(k)==1 for k in fields):return
    j,k=map(a.index,fields)
    rows=[(i,row[0],D(row[j])*D(row[k])) for i,row in enumerate(grid[1:],2)
          if row[0] and num(row[j]) and num(row[k]) and not re.search('合计|小计|总计',row[0])]
    if len(rows)!=len(grid)-1 or len(set(r[1]for r in rows))!=len(rows) or len(rows)<2:return
    text='、'.join(f'{n}约{v}兆瓦时'for _,n,v in rows)
    yield result('分区年电量折算',[i for i,_,_ in rows],[1,j+1,k+1],
                 f'按装机容量与年等效小时折算，{text}，合计约{sum(v for _,_,v in rows)}兆瓦时。折算值不代表实测上网电量。','容量 × 等效小时后求和')

def residual(grid):
    for j,h in enumerate(grid[0]):
        if not re.fullmatch(r'实测值[-－−]计算值[（(]m[)）]',h.strip()):continue
        if j<3 or len(grid)<5 or grid[1][j-2:j]!=['实测值','计算值']:continue
        records=[]
        for i,row in enumerate(grid[2:],3):
            if not all(num(v) for v in row[j-2:j+1]):return
            x,y,d=map(D,row[j-2:j+1])
            if x-y!=d:return
            records.append((i,d))
        lo=min(v for _,v in records);hi=max(v for _,v in records)
        if lo>=0 or hi<0:
            direction='不高于' if lo>=0 else '高于'
            yield result('偏差方向与解释约束',[i for i,d in records],[j-1,j,j+1],
                f'按实测值减计算值，残差介于{lo}米和{hi}米之间，计算值均{direction}实测值。解释偏差时应先核对高程基准及边界条件，不能仅凭同向偏差锁定某个模型参数。','逐行差值与符号检验')

def extend(idx,stats):
    facts=[]
    for k,t in idx.items():
        if t['kind']!='table' or any('隔离'in z['method']for z in stats[k]):continue
        grid=expanded_rows(t)
        for rule in (loads,residual,paired):
            for item in rule(grid):
                if rule is paired and any('扰动面积'in z['text'] and '恢复面积'in z['text']for z in stats[k]):continue
                stats[k].append(item)
        for row in times(t):
            facts.append(row)
            if row['sign']=='=':continue
            word={'≥':'不早于','>=':'不早于','>':'晚于','<':'早于','≤':'不晚于','<=':'不晚于'}[row['sign']]
            stats[k].append(result('时间边界及换算',row['rows'],row['columns'],
                 f"{row['subject']}的{row['axis']}列记为{row['value']}，即{word}起算后{row['minutes']}分钟。该界限不能当作精确时刻。",
                 '小时 × 60 ＋ 分钟，保留原比较符'))
    return facts
