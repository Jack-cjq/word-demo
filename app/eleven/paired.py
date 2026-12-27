"""Check signed difference rows, using displayed precision and no inferred series."""
from decimal import Decimal
import re
from ten.checks import num,fmt


def paired_rows(x):
    if x['kind']!='table' or not x['grid']:return
    h,*data=x['grid']
    if not h or '月份' not in h[0] or len(h)<13:return
    if [v.rstrip('月') for v in h[1:13]]!=list(map(str,range(1,13))):return
    if any(len(row)!=len(h) for row in data):return
    names={r[0]:i for i,r in enumerate(data,2) if r[0]}
    if len(names)!=len(data):return
    for key,n in names.items():
        labels=re.split(r'\s*[-−－]\s*',key)
        if len(labels)!=2 or any(v not in names for v in labels):continue
        a,b=labels
        yield names[a],names[b],n


def differences(x):
    grid=x['grid']
    pairs=list(paired_rows(x))
    out=[]
    for i,j,n in pairs:
        a,b,d=[grid[k-1]for k in (i,j,n)]
        valid=[c for c in range(1,13) if all(num(row[c]) for row in (a,b,d))]
        off=[c for c in valid if Decimal(a[c])-Decimal(b[c])!=Decimal(d[c])]
        if not off:continue
        col=max(off,key=lambda c:abs(Decimal(a[c])-Decimal(b[c])))
        delta=Decimal(a[col])-Decimal(b[col])
        text=(f'按“{a[0]}”减“{b[0]}”复核，{len(valid)}组完整月值中有{len(off)}组与“{d[0]}”栏存在尾数或数值差异。'
              f'例如{col}月，按列示值{a[col]}减{b[col]}得{fmt(delta)}，差值栏为{d[col]}。应调阅未舍入的数据后再判断偏差来源。')
        out.append(dict(method='逐月核对差值行的两个操作数',text=text,rows=[i,j,n],columns=[c+1 for c in valid]))
    annual=[j for j,v in enumerate(grid[0]) if v in ('年均','年平均','年均值')]
    if len(annual)!=1:return out
    col=annual[0]
    for i,j,n in pairs:
        for left,right,_ in pairs:
            if i!=left or right<=j:continue
            a,b=grid[j-1],grid[right-1]
            if not num(a[col]) or not num(b[col]):continue
            diff=Decimal(b[col])-Decimal(a[col])
            unit='℃' if '℃' in x['title'] and all('温' in v[0] for v in (a,b)) else ''
            text=(f'按年均栏，{a[0]}为{a[col]}{unit}，{b[0]}为{b[col]}{unit}，两者相差{fmt(abs(diff))}{unit}。'
                  f'两项各自与{grid[i-1][0]}的差值不能直接作为两者之间的差值。')
            out.append(dict(method='同一基准的两组年均列交叉复算',text=text,rows=[i,j,right],columns=[1,col+1]))
    return out


def scope_issue(text,paired):
    if not paired:return ''
    if len(paired)>1 and re.search(r'(?:最大|最小|年均).{0,6}差.{0,4}\d', text):
        return '不同情景的差值不能拼接为一个时序'
    if re.search(r'年均.{0,3}差.{0,3}\d',text):
        return '年均差值应按两个具名对象复算'
    if '差' in text and re.search(r'\d月.{0,35}差[为达约]?-?\d', text):
        for x in paired:
            for i,j,n in paired_rows(x):
                a,b,d=[x['grid'][k-1] for k in (i,j,n)]
                for c in range(1,13):
                    if (all(num(r[c])for r in (a,b,d)) and Decimal(a[c])-Decimal(b[c])!=Decimal(d[c])
                        and re.search(r'(?<!\d)'+str(c)+'月[^；。]{0,55}差[为达约]?'+re.escape(d[c])+r'(?!\d)',text)):
                        return '正文引用的差值与所列原值相减不一致'
    return ''
