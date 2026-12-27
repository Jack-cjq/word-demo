"""Field-aware statistics and within-project evidence links, independent of document layout."""
from collections import Counter,defaultdict
from decimal import Decimal
import re
from studio.rows import expanded_rows
from atlas.claims import sentences,amounts
from ten.knowledge import grams

def display(v):return format(v,'f').rstrip('0').rstrip('.')if '.' in format(v,'f')else str(v)

def sample(x,limit):
    rows=['｜'.join(row)for row in expanded_rows(x)]
    if sum(map(len,rows))+len(rows)<=limit:return '\n'.join(rows)
    take=set()
    for j in dict.fromkeys([0,1,len(rows)-1,2,len(rows)//2]+[len(rows)*i//12 for i in range(1,12)]+list(range(len(rows)))):
        if j<len(rows) and (j<2 or len(rows[j])<=limit):
            take.add(j);limit-=len(rows[j])+1
    return '完整记录节选，未展示的行已在首读中处理，节选不代表全样本。\n'+'\n'.join(rows[i]for i in sorted(take))

def calculate(x):
    """Apply operations only to explicit, compatible measures. Never count blanks as zero."""
    grid=expanded_rows(x)
    head=grid[0]
    result=[]
    def add(text,method,rows,cols):
        result.append(dict(text=text.replace("\n",""),method=method,rows=rows,columns=cols))
    if len(head)<2 or any(x['merges'] and m[1]==1 and m[3]>1 for m in x['merges']):return []
    if not head[0] or re.search('序号|编号|序数',head[0]):return []
    use=[(i,row)for i,row in enumerate(grid[1:],2) if row[0] and len(row[0])<25 and not re.search('合计|全计|总计|汇总|平均|总量|小计|最大|最小|同左|^注|^计$',re.sub(r'\s+','',row[0]))]
    if len(set(row[0] for i,row in use))!=len(use):return []
    numeric=re.compile(r'^[+-]?\d{1,8}(?:\.\d+)?$')
    for j,h in enumerate(head[1:],1):
        if not h or len(h)>38 or head.count(h)>1 or re.search('编号|序号|年份|经度|纬度|代码|等级|桩号|联系方式|电话|月份|日期|时间|型号|同左',h):continue
        if not re.search('量|位|数|高|宽|深|面积|浓度|流速|密度|长度|距离|规模|容量|声级|比重|费用|万元|温度|水温|投资|功率|效率|质量|率|[（(].+[）)]',h):continue
        vals=[(Decimal(row[j]),i,row[0]) for i,row in use if numeric.fullmatch(row[j].strip())]
        if len(vals)<2 or len(vals)!=len(use):continue
        a,b=min(vals),max(vals)
        if a[0]==b[0]:continue
        add(f'按{head[0]}分列的记录中，{h}的数值范围为{display(a[0])}至{display(b[0])}，两个端值分别见于{a[2]}和{b[2]}。','同列非汇总记录范围',[a[1],b[1]],[1,j+1])
        if len(result)==2:break
    for prefix in ('浓度','流量','水温','声级','水位','负荷','实测值','噪声','电场强度'):
        a=next((j for j,h in enumerate(head)if prefix in h and re.search('实测|天然|治理前|背景|入口',h)),None)
        b=next((j for j,h in enumerate(head)if prefix in h and re.search('预测|下泄|治理后|出口|计算',h)),None)
        if not a or not b or a==b:continue
        left,right=[re.findall('[（(]([^）)]+)[）)]',head[j])for j in [a,b]]
        if not left or left!=right:continue
        pairs=[(abs(Decimal(row[a])-Decimal(row[b])),i,row) for i,row in use if all(numeric.fullmatch(row[j])for j in (a,b))]
        if pairs:
            v,i,row=max(pairs)
            add(f'{row[0]}的{head[a]}为{row[a]}，{head[b]}为{row[b]}，两者相差{display(v)}{left[0]}。','同一行同单位的绝对差',[i],[1,a+1,b+1])
    return result

def connect(p):
    idx={x['id']:x for x in p['items'] if x['kind']=='table'}
    index=defaultdict(set)
    for k,x in idx.items():
        for row in expanded_rows(x)[1:]:
            for val in row[:3]:
                if 3<=len(val)<=18 and re.search('[一-龥]{2}',val) and not re.search(r'^\d|同左|合计|序号|名称|编号|备注|其他|阶段|统计|总量|联系电话|有限公司|负责人',val):
                    index[val].add(k)
    result={}
    for g in p['plan']:
        own=set(g['ids']);shared=defaultdict(list)
        for v,keys in index.items():
            if 1<len(keys)<=14 and own&keys:
                for k in keys-own:shared[k].append(v)
        candidates=[]
        terms=grams(' '.join(idx[k]['title']for k in g['ids']))
        for k,x in idx.items():
            if k in own:continue
            overlap=grams(x['title'])&terms
            n=len(overlap)
            if k not in shared and n<3:continue
            score=10*min(len(shared[k]),3)+min(n,10)+2*(g['chapter']!=x['chapter'])
            candidates.append(dict(k=k,score=score,objects=shared[k][:4],terms=sorted(overlap)[:6]))
        result[g['code']]=sorted(candidates,key=lambda t:(-t['score'],t['k']))[:3]
    return result
