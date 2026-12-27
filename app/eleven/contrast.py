"""Reproducible tests of paired observations, reversals and temporal exceptions."""
from decimal import Decimal as D
from collections import defaultdict
import re
from studio.rows import expanded_rows
from ten.checks import num,fmt
from eleven.relations import clean

TOTAL=re.compile('小计|总计|合计|累计|平均|最大|最小|总量|序号|同左|^注')
PERIOD=re.compile(r'^(?:\d{4}年?|\d{1,2}(?:[-~～]\d{1,2})?月|枯水期|丰水期|平水期|昼间|夜间)$')
def tests(x):
    grid=expanded_rows(x)
    if len(grid)<3:return []
    h=list(map(clean,grid[0]));sub=list(map(clean,grid[1]))
    out=[]
    def add(label,text,rows,cols):
        out.append(dict(text=text.replace('\n',''),method=label,rows=sorted(set(rows)),columns=sorted({j+1 for j in cols})))
    def contrast(subject,a,b,items,cols):
        if len(items)<2 or a==b or not subject or not a or not b:return
        if any(not key or len(key)>28 or TOTAL.search(key) for key,i,u,v in items):return
        if len({k for k,i,u,v in items})!=len(items):return
        changes=[(v-u,key,i,u,v) for key,i,u,v in items]
        largest=max(changes,key=lambda q:abs(q[0]))
        rev=[item for item in changes if item[0]*largest[0]<0]
        if largest[0]==0:return
        def example(t):
            d,key,_,u,v=t
            return f'{key}在{a}为{fmt(u)}，在{b}为{fmt(v)}'
        lead=f'{subject}按同一对象配对，{len(items)}组有效记录中，{b}比{a}偏高的有{sum(t[0]>0 for t in changes)}组，偏低的有{sum(t[0]<0 for t in changes)}组。'
        if rev:
            text=lead+example(largest)+'，而'+example(max(rev,key=lambda q:abs(q[0])))+'，两者方向相反。'
        else:
            text=lead+example(largest)+f'，对应的绝对差为{fmt(abs(largest[0]))}。'
        add('按对象配对，检查差值方向及极端样本',text,[i for _,i,u,v in items],cols)
    if '实测值' in sub and '计算值' in sub:
        a,b=sub.index('实测值'),sub.index('计算值')
        if b==a+1 and h[b]=='同左' and h[a]:
            pairs=[(D(r[a])-D(r[b]),i,r) for i,r in enumerate(grid[2:],3) if num(r[a]) and num(r[b]) and r[0] and not TOTAL.search(r[0])]
            if b+1<len(h) and '实测值-计算值' in h[b+1]:
                bad=[(i,r[0]) for d,i,r in pairs if not num(r[b+1]) or abs(D(r[b+1])-d)>D('.001')]
                if bad:
                    add('校核残差恒等式，异常行隔离','、'.join(dict.fromkeys(name for i,name in bad))+f'涉及的{len(bad)}行未通过实测值减计算值与所列差值的一致性检查。须回查原表的分列位置及计算底稿，暂不据此评价整体拟合程度。',[i for i,n in bad],[0,a,b,b+1])
                    return out
            if len(pairs)>2:
                d,i,r=max(pairs,key=lambda v:abs(v[0]))
                mean=sum(abs(v)for v,i,r in pairs)/len(pairs)
                add('同量纲残差及平均绝对误差',f'{h[a]}的{len(pairs)}组配对值按实测值减计算值复核，正差{sum(v>0 for v,i,r in pairs)}组，负差{sum(v<0 for v,i,r in pairs)}组。平均绝对误差约为{fmt(mean)}。{r[0]}{r[1] if h[1]=="同左" and r[1]!="同左" else ""}的实测值为{r[a]}，计算值为{r[b]}，对应残差为{fmt(d)}。误差取绝对值后再平均，可避免正负偏差相互抵消。',[i for v,i,r in pairs],[0,a,b])
    for j in range(1,len(h)-1):
        if h[j]=='同左' or h[j+1]!='同左' or not PERIOD.fullmatch(sub[j]) or not PERIOD.fullmatch(sub[j+1]):continue
        if j+2<len(h) and h[j+2]=='同左':continue
        if h[j] in ('月份','时间','年份'):continue
        contrast(h[j],sub[j],sub[j+1],[(h[0]+clean(r[0]),i,D(r[j]),D(r[j+1])) for i,r in enumerate(grid[2:],3) if num(r[j]) and num(r[j+1])],[0,j,j+1])
    if '同左' in h and len(grid)>4:
        for j in range(1,len(h)-1):
            if h[j+1]!='同左' or not re.search('比例|占比',h[j]) or sub[j]==sub[j+1] or not all(sub[j:j+2]):continue
            rows=[(i,r) for i,r in enumerate(grid[2:],3) if r[0] and not TOTAL.search(r[0]) and all(num(r[c]) for c in (j,j+1))]
            if len(rows)<3:continue
            (i,left),(n,right)=[max(rows,key=lambda t:D(t[1][c]))for c in (j,j+1)]
            if i==n or D(left[j])<=D(right[j]) or D(right[j+1])<=D(left[j+1]):continue
            add('两种构成指标的排序反转',f'按{h[j]}同时列值的项目比较，{left[0]}的{sub[j]}项为{left[j]}，高于{right[0]}的{right[j]}。按{sub[j+1]}项比较，两者分别为{left[j+1]}和{right[j+1]}，顺序发生反转。识别主要组成时须说明采用的统计口径。',[a for a,b in rows],[0,j,j+1])
    # A categorical column between the key and measured fields.
    for j in range(1,min(len(h)-1,4)):
        if not (h[j] in ('同左','工况','时段','情景','方案','时期','年份','时间') or '阶段' in h[j]):continue
        by=defaultdict(dict)
        duplicate=set()
        for i,r in enumerate(grid[1:],2):
            name='、'.join(clean(t)+('年' if re.fullmatch(r'(?:19|20)\d\d',t) and h[m]=='年份' else '') for m,t in enumerate(r[:j]))
            value=clean(r[j])
            if not name or not value or TOTAL.search(name+value):continue
            if value in by[name]:duplicate.add(name)
            by[name][value]=(i,r)
        labels=list(dict.fromkeys(w for v in by.values() for w in v))
        if len(labels)!=2 or not (all(PERIOD.fullmatch(w)for w in labels) or set(labels) in [{'有工程','无工程'},{'现状','预测'},{'实施前','实施后'}]):continue
        a,b=labels
        for k in sorted(range(j+1,len(h)),key=lambda c:h[c] not in ('合计','总量')):
            if not h[k] or h.count(h[k])!=1 or re.search('增长|序号|编号|同左|经度|纬度|代码',h[k]):continue
            items=[]
            for name,v in by.items():
                if name in duplicate or a not in v or b not in v:continue
                i,r=v[a];n,t=v[b]
                if num(r[k]) and num(t[k]):items.append((name,i,n,D(r[k]),D(t[k])))
            if len(items)<2:continue
            count=len(out)
            contrast(h[k],a,b,[(name,i,u,v)for name,i,n,u,v in items],[*range(j+1),k])
            if len(out)>count:
                out[-1]['rows']=sorted([r for _,i,n,u,v in items for r in [i,n]])
                break
    # Short time series per object. A turning point can contradict an endpoint-only reading.
    year=next((j for j,v in enumerate(h[:3]) if v in ('年份','时间','年度','同左') and sum(bool(re.fullmatch(r'(?:19|20)\d\d年?',r[j]))for r in grid[1:])>=3),None)
    if year is not None:
        for c in range(year+1,len(h)):
            if not h[c] or h.count(h[c])!=1 or re.search('同左|编号|代码|等级|日期|时间',h[c]):continue
            label=h[c]
            if c+1<len(h) and h[c+1]=='同左':
                if not sub[c] or num(sub[c]) or sub[c]=='同左':continue
                label=sub[c]+'的'+h[c]
            points=defaultdict(list)
            for i,r in enumerate(grid[1:],2):
                if re.fullmatch(r'(?:19|20)\d\d年?',r[year]) and num(r[c]):
                    points[''.join(r[:year])].append((r[year].strip('年'),D(r[c]),i))
            for obj,seq in points.items():
                if len(seq)<3 or len({a for a,v,i in seq})!=len(seq) or TOTAL.search(obj):continue
                seq.sort()
                a,b=seq[0],seq[-1]
                middle=max(seq,key=lambda v:abs(v[1]-(a[1]+b[1])/2))
                if middle in (a,b):continue
                if year+1<c and any(not num(r[m]) for r in grid[1:] for m in range(year+1,c) if re.fullmatch(r'(?:19|20)\d\d年?',r[year])):continue
                add('逐年内点与首末两期对照',f'{obj}{label}在{a[0]}年和{b[0]}年分别为{fmt(a[1])}和{fmt(b[1])}。其间{middle[0]}年为{fmt(middle[1])}，超出两端值构成的区间。单看首末年份会忽略期内的反向变化。',[i for y,v,i in seq],[*range(year+1),c])
                return out
    return out
