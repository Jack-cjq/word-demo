"""Reconcile reporting boundaries, cessation observations and budget scope from source columns."""
import re
from decimal import Decimal as D
from ten.checks import num,fmt
from studio.rows import expanded_rows

def record(k,method,rows,cols,text,formula):
    return dict(k=k,method=method,rows=rows,columns=cols,text=text,formula=formula,version=1)

def scopes(k,t,grid):
    if len(grid)<5:return
    for i,label in enumerate(grid[1]):
        if i<3 or not re.search('占比|比例',label) or not re.search('%|％',label):continue
        basis,item=grid[1][i-2:i]
        if not basis or not item or item=='同左' or basis==item:continue
        pairs=[]
        for j,row in enumerate(grid[2:],3):
            if not re.search('小计|总计',row[0]):continue
            raw=row[i-2:i+1]
            if all(num(v) for v in raw):
                x,y,z=map(D,raw)
                if x>0 and 0<y<=x and abs(100*y/x-z)<=D('.051'):pairs.append((j,row[0],x,y,z))
        if len(pairs)!=2:continue
        (a,l,x,y,z),(b,m,u,v,w)=pairs
        if x==u or y!=v:continue
        units=re.findall(r'[（(]([a-zA-Z²³]+)[)）]',grid[0][i-2])
        if len(units)!=1:continue
        unit=units[0]
        msg=(f'{item}在两组汇总中均列为{fmt(y)}{unit}。按{l}的{basis}{fmt(x)}{unit}复算，占{fmt(z)}%；'
             f'按{m}的{basis}{fmt(u)}{unit}复算，占{fmt(w)}%。比例变化源于分母范围，不能据此认定工程规模发生变化。')
        yield record(k,'同一分子与不同汇总范围',[a,b],[1,i-1,i,i+1],msg,'分项 ÷ 各自汇总基数 × 100%，按表列精度核对')

def cessation(k,t,grid):
    head=grid[0]
    if len(grid)<4 or not re.search('时刻|时间',head[0]):return
    cols=[j for j,v in enumerate(head) if re.search('最大浓度|浓度增加',v)]
    if len(cols)!=1:return
    j=cols[0]
    if j!=2:return
    for i,row in enumerate(grid[2:],2):
        if row[1] not in ('停','停工','停止') or grid[i-1][1] not in ('开','作业','施工'):continue
        prior=grid[i-1]
        if not (num(prior[j]) and num(row[j]) and prior[0] and row[0]):continue
        delta=D(row[j])-D(prior[j])
        word='降低' if delta<0 else '升高' if delta else '变化'
        msg=(f'{prior[0]}作业时，{re.sub(r"\s+","",head[j])}为{prior[j]}；'
             f'{row[0]}记录为停，数值为{row[j]}，较前一时刻{word}{fmt(abs(delta))}。'
             '这一对时刻只反映两次观测或计算值之差，不能把后一个时刻直接作为影响消失时间。')
        if len(row)>3 and all(v in ('—','-','') for v in row[3:]):msg+='范围栏未列有效数值，不能据此填写为零。'
        yield record(k,'工况切换前后相邻记录',[i,i+1],list(range(1,len(head)+1)),msg,'停工时刻列值 − 前一作业时刻列值')

def funds(k,t,grid):
    if '万元' not in t['title']+' '.join(grid[0]):return
    for i,h in enumerate(grid[0]):
        if not re.search('费用|投资|金额|预算|经费',h) or '单价' in h:continue
        total=[(j,D(row[i])) for j,row in enumerate(grid,1) if row[0] in ('总计','合计') and num(row[i])]
        if len(total)!=1 or not total[0][1]:continue
        end,amount=total[0]
        parts=[];rows=[]
        for j,row in enumerate(grid[:end-1],1):
            label=t['grid'][j-1][0]
            if not re.fullmatch(r'[\d.、\s]*[\u4e00-\u9fff]{1,15}(?:验收|监理|监测|预备费|管理费)(?:费)?',label):continue
            if not num(row[i]) or not 0<D(row[i])<amount:continue
            name=re.sub(r'^[\d.、\s]+','',label)
            parts.append(f'{name}{row[i]}万元（{fmt(round(D(row[i])*100/amount,2))}%）')
            rows.append(j)
        if not parts:continue
        msg=(f'按本表合计{fmt(amount)}万元核算，'+'、'.join(parts)+'。'
             '各项占比反映预算安排，核验时还需逐项对照工作记录、费用凭证和实际成果。')
        yield record(k,'管理环节预算占比',[*rows,end],[1,i+1],msg,'列支金额 ÷ 全表合计 × 100%')


def derive(p):
    for t in p['items']:
        if t['kind']!='table':continue
        grid=expanded_rows(t)
        for method in (scopes,cessation,funds):
            yield from method(t['id'],t,grid)
