"""Final cross-check of denominators, paired periods and grouped column axes."""
from collections import defaultdict
from decimal import Decimal as D
import re
from studio.rows import expanded_rows
from ten.checks import fmt,num
from twelve.analysis import fact

def relative(a,b):
    return f'{100*D(a)/D(b):.2f}%'

def shares(g):
    # A sub-heading may denote a different denominator from the one at the left.
    if len(g)<4:return
    h,u=g[:2]
    for col in range(3,len(h)):
        if not re.fullmatch('(?:占比|比例|百分比)[（(][%％][）)]',u[col]):continue
        if h[col]!='同左' or h[col-1]!='同左' or h[col-2] in ('','同左'):continue
        a,b=col-2,col-1
        if u[a]==u[b] or not u[a] or not u[b]:continue
        data=[]
        for i,r in enumerate(g[2:],3):
            if re.search('合计|总计|小计|^注',r[0]):continue
            if not all(num(v) for v in r[a:col+1])or not r[0]:break
            x,y,z=map(D,r[a:col+1])
            if not 0<=y<=x or x<=0 or abs(y*100/x-z)>D('.051'):break
            data.append((z,i,r))
        else:
            if len(data)<3 or len({r[0]for _,_,r in data})!=len(data):continue
            top=max(data)
            biggest=max(data,key=lambda v:D(v[2][b]))
            least=min(data)
            dev=max(abs(D(r[b])*100/D(r[a])-z)for z,i,r in data)
            txt='按'+h[a]+'分组，以'+u[a]+'为分母计算'+u[b]+f'的比例，与表列占比的最大绝对偏差约为{fmt(dev)}个百分点。'
            txt+='；'.join(r[0]+'为'+r[b]+'／'+r[a]+'，约'+relative(r[b],r[a]) for _,i,r in (top,least))+'。'
            if top[0]>biggest[0]:
                txt+='分项量最大的是'+biggest[2][0]+'，其占比低于最高值，筛查时应分别考虑绝对规模和相对强度。'
            yield fact('逐行校核分母和占比',txt,[i for _,i,_ in data],[1,a+1,b+1,col+1])

def split_shares(g):
    if len(g)<5:return
    h,u=g[:2]
    if h[-1] not in ('总量','合计') or not u[-1]:return
    pairs=[j for j in range(2,len(h)-2) if u[j]==u[-1] and u[j+1]=='%' and h[j+1]=='同左']
    if len(pairs)<2:return
    groups=defaultdict(list)
    for i,r in enumerate(g[2:],3):
        if not r[0] or not all(num(s)for s in r[2:]):return
        groups[r[0]].append((i,r))
    for key,parts in groups.items():
        if len(parts)!=3 or len(set(r[1]for _,r in parts))<3:continue
        total,a,b=[r for _,r in parts]
        if total[1]not in ('合计','总量') or D(total[-1])<=0:continue
        if not all(D(total[j])>0 and abs(D(total[j])*100/D(total[-1])-D(total[j+1]))<=D('.1')
            and all(abs(D(r[j])*100/D(total[j])-D(r[j+1]))<=D('.1') for r in [a,b])for j in pairs):continue
        j=max(pairs,key=lambda c:abs(D(a[c+1])-D(b[c+1])))
        p=max(pairs,key=lambda c:D(total[c]))
        if j==p:continue
        text=f'{key}的{h[p]}列示{total[p]}{u[p]}，占总量{total[-1]}{u[-1]}的{total[p+1]}%。'
        text+=f'分项构成差异最大的是{h[j]}，以该项{total[j]}{u[j]}为基数，{a[1]}为{a[j]}{u[j]}（{a[j+1]}%），{b[1]}为{b[j]}{u[j]}（{b[j+1]}%）。后两项比例不能作为各自占全部总量的比例。'
        yield fact('总量构成和内部构成分母分离',text,[i for i,_ in parts],range(1,len(h)+1))

def period_columns(g):
    if len(g)<4:return
    h,u=g[:2]
    leaders=[j for j,v in enumerate(h)if v and v!='同左'and j+1<len(h) and h[j+1]=='同左']
    if len(leaders)!=2:return
    a,b=leaders
    if not a or h[a]==h[b] or not re.fullmatch('.{1,6}(?:期|季|年度|方案)',h[a]) or not re.fullmatch('.{1,6}(?:期|季|年度|方案)',h[b]):return
    if u[a:b]!=u[b:] or not all(u[b:]) or '同左'in u[b:]:return
    for j in range(b-a):
        vals=[]
        for i,r in enumerate(g[2:],3):
            key=r[a-1]
            if not key or len(key)>35 or key=='同左' or re.search('合计|总计|小计|^注',key):continue
            if not all(num(r[k])for k in (a+j,b+j)):continue
            x,y=r[a+j],r[b+j]
            vals.append((abs(D(x)-D(y)),i,key,x,y))
        if len(vals)<2 or len({z[2]for z in vals})!=len(vals) or max(vals)[0]==0:continue
        big,small=max(vals),min(vals)
        text=u[b+j]+'按'+h[a]+'和'+h[b]+'配对，'
        text+=f'绝对差最大的一组为{big[2]}，列值由前者的{big[3]}变为后者的{big[4]}，相差{fmt(big[0])}。'
        if small[0]<big[0]:text+=f'对照{small[2]}，两者分别为{small[3]}和{small[4]}，相差{fmt(small[0])}，各组不宜采用同一差值。'
        yield fact('同指标跨情景分组对比',text,[z[1] for z in vals],[a,a+j+1,b+j+1])

def baseline(g):
    if len(g)<4 or g[0][1:2]!=['时段'] or len(g[0])<4:return
    h,u=g[:2]
    if len(set(u[2:]))!=len(u)-2 or not all(u[2:]) or '同左' in u[2:]:return
    pairs=defaultdict(list)
    for i,r in enumerate(g[2:],3):
        if not r[0] or not all(num(v)for v in r[2:]):return
        pairs[r[0]].append((i,r))
    for key,records in pairs.items():
        if len(records)!=2:continue
        (i,a),(j,b)=records
        if not re.fullmatch('多年平均|基准期|基期',a[1]) or a[1]==b[1] or not b[1]:continue
        changes=[(D(b[t])-D(a[t]),t)for t in range(2,len(h))]
        lo,hi=min(changes),max(changes)
        if lo[0]>=0 or hi[0]<=0:continue
        def info(z):
            t=z[1]
            return u[t]+'由'+a[t]+'变为'+b[t]
        text=f'{key}按{a[1]}、{b[1]}的顺序对照，{info(hi)}，{info(lo)}。两组变化方向相反，应分别选取比较基准，不能用单一趋势概括。'
        yield fact('分区基准与方向变化',text,[i,j],range(1,len(h)+1))

def yearly(g):
    h=g[0]
    if h[0] not in ('年份','年度','时间','年')or len(h)<3 or len(g)<5:return
    if g[-1][0] not in ('合计','总计'):return
    data=[(i,r) for i,r in enumerate(g[1:-1],2)if re.fullmatch(r'(?:19|20)\d\d年?',r[0])]
    if len(data)<3 or len(data)!=len(g)-2-int(g[1]==h):return
    years=[int(r[0][:4])for i,r in data]
    if years!=sorted(set(years)) or years[-1]-years[0]==len(years)-1:return
    diffs=[]
    for j,label in enumerate(h[1:],1):
        if not label or label=='同左' or not all(num(row[j])for i,row in data) or not num(g[-1][j]):continue
        total=sum(D(row[j])for i,row in data)
        if total!=D(g[-1][j]):diffs.append((j,label+'的列示年份之和为'+fmt(total)+'，合计栏为'+g[-1][j]))
    if diffs:
        msg=f'{years[0]}年至{years[-1]}年之间仅列出{len(years)}个年份。'+'；'.join(t for _,t in diffs[:3])+'。合计可能还包括中间年度，应核实逐年序列及累计区间，不能据简表推断计算错误。'
        yield fact('非连续年度与累计口径',msg,[i for i,r in data]+[len(g)],[1]+[j+1 for j,t in diffs[:3]])

def period_extremes(g):
    # Columns with the same sub-heading refer to different parent indicators.
    if len(g)<6 or g[0][0]not in ('年份','年度','时间','年') or '同左' not in g[0]:return
    h,u=g[:2]
    if not all(re.fullmatch(r'(?:19|20)\d\d年?',r[0])for r in g[2:]):return
    years=[int(r[0][:4])for r in g[2:]]
    if sorted(set(years))!=years:return
    parent=''
    groups=defaultdict(list)
    for j in range(1,len(h)):
        if h[j]!='同左':parent=re.split('[（(]',h[j])[0]
        if not parent or not u[j] or u[j]=='同左' or not all(num(r[j]) for r in g[2:]):continue
        vals=[(D(r[j]),r[0])for r in g[2:]]
        peak=max(vals)
        if sum(v==peak[0]for v,t in vals)!=1:continue
        groups[parent].append((j,u[j],peak,min(vals)))
    for label,vals in groups.items():
        if not 2<=len(vals)<=5 or len({v[1]for v in vals})!=len(vals) or len({v[2][1]for v in vals})<2:continue
        text=label+'按表列单位逐列核对，'+'；'.join(f'{key}最高值为{fmt(hi[0])}（{hi[1]}），最低值为{fmt(lo[0])}（{lo[1]}）'for j,key,hi,lo in vals[:5])
        text+='。最高值并非同时出现，不能将不同年份的峰值组合为同一年实况。'
        yield fact('不同分区的峰值年份核对',text,range(3,len(g)+1),[1]+[v[0]+1 for v in vals[:5]])

def components(g):
    h=g[0]
    if len(g)<5 or len(h)<4 or h[0]!='序号' or g[-1][0]!='合计' or not num(g[-1][-1]):return
    if not h[-1] or h[-1]=='同左':return
    total=D(g[-1][-1])
    if total<=0:return
    by=defaultdict(list)
    for i,r in enumerate(g[1:-1],2):
        if not r[1] or r[1]=='同左' or len(r[1])>36 or not num(r[-1]) or D(r[-1])<0:return
        by[r[1]].append((i,r))
    if len(by)<2:return
    points=[]
    for obj,rows in by.items():
        parts=[r for _,r in rows if r[2]!='小计']
        sums=[r for _,r in rows if r[2]=='小计']
        if not parts or len(sums)>1:return
        quantity=sum(D(r[-1])for r in parts)
        if sums and quantity!=D(sums[0][-1]):return
        points.append((quantity,obj,parts))
    if sum(v for v,k,rows in points)!=total:return
    big,key,records=max(points)
    if sum(v==big for v,k,rows in points)!=1:return
    txt=f'按{h[1]}归并{h[-1]}，仅加总分项，不重复计入小计。{len(points)}组分项之和为{fmt(total)}，与合计相符。其中{key}为{fmt(big)}，占{relative(big,total)}。'
    if len(records)>1:
        part=max(records,key=lambda r:D(r[-1]))
        if part[2] and len(part[2])<36:txt+=f'该组中以{part[2]}列示量较大，为{part[-1]}，占组内{relative(part[-1],big)}。组内占比与全表占比采用不同基数。'
    yield fact('去重小计并核对构成',txt,range(2,len(g)+1),[1,2,3,len(h)])

def counts(g):
    if len(g)<6 or len(g[0])<3 or g[0][:2]!=['时间','项目'] or g[0][2][-2:]!='总数':return
    data=[(i,r)for i,r in enumerate(g[2:],3) if r[1]=='件数' and re.fullmatch(r'\d{4}年?',r[0])]
    totals=[(i,r)for i,r in enumerate(g[2:],3)if r[0]in ('合计','总计')and r[1]=='件数']
    if len(data)<2 or len(totals)!=1 or len({r[0][:4]for _,r in data})!=len(data):return
    i,t=totals[0]
    cols=[j for j in range(2,len(t))if num(t[j]) and D(t[j])!=int(D(t[j])) and g[1][j]!='同左']
    if not cols:return
    msg='总计行按件数列出的'+ '、'.join(g[1][j]+'为'+t[j]for j in cols)+'，均含非整数。'
    if all(num(r[2])for _,r in data) and num(t[2]):
        msg+=f'按{len(data)}条年度记录逐年相加，{g[0][2]}为{fmt(sum(D(r[2])for _,r in data))}，总计栏为{t[2]}。'
    msg+='应核实有无折算、分类权重或录入偏差，核实前不将小数直接解释为独立事件次数。'
    yield fact('计数列整数性与汇总口径',msg,[j for j,r in data]+[i],[1,2,3]+[j+1 for j in cols])

def supplement(p,stats):
    from twelve.ambiguity import guard
    for x in p['items']:
        if x['kind']!='table':continue
        k=x['id']
        if any('隔离'in v['method'] for v in stats[k]):continue
        guard(x,stats[k])
        grid=expanded_rows(x)
        for rule in [shares,split_shares,period_columns,baseline,yearly,period_extremes,components,counts]:
            for v in rule(grid):
                if v not in stats[k]:stats[k].append(v)
