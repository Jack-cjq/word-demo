"""Local consistency checks for a quantity's row, column and time range."""
import re
from decimal import Decimal
from collections import defaultdict
from studio.rows import expanded_rows
from atlas.claims import amounts,terms
from ten.checks import num

def compact(v):
    return re.sub(r'[\s（）()]+','',v)

def monthly_claim(line,grid):
    match=re.search(r'(?<!\d)(1[0-2]|[1-9])月?\s*[-至到~～—]\s*(1[0-2]|[1-9])月[^。]{0,36}?(?:均|均为|均提升至|均达到|均维持在)(?:为|提升至|达到|维持在)?\s*(\d+(?:\.\d+)?)',line)
    if not match:return ''
    month=next((i for i,r in enumerate(grid[:2])if all(str(m)+'月'in r for m in range(1,13))),None)
    if month is None:return ''
    a,b,v=match.groups()
    cols=[grid[month].index(str(m)+'月') for m in range(int(a),int(b)+1)]
    if len(cols)<2:return ''
    rows=[r for r in grid[month+1:]if all(num(r[j])for j in cols)]
    if rows and all(any(Decimal(r[j])!=Decimal(v)for j in cols)for r in rows):
        return '逐月核对后不存在所述连续等值记录'
    return ''

def coordinate_claim(line,x):
    grid=expanded_rows(x)
    line=compact(line)
    issue=monthly_claim(line,grid)
    if issue:return issue
    head=grid[0]
    names=[(line.index(h),j) for j,h in enumerate(map(compact,head)) if len(h)>=3 and h in line and h!='同左'and not re.search('序号|名称|合计|编号|单位',h)]
    names.sort()
    if len(names)>=2 and '分别为' in line:
        tail=line.split('分别为',1)[1]
        values=re.match(r'\d+(?:\.\d+)?(?:[、，,和及]\d+(?:\.\d+)?)+',tail)
        if values:
            seq=re.split('[、，,和及]',values.group())
            if len(seq)==len(names):
                rows=[r for r in grid[1:] if all(num(r[j])for _,j in names)]
                if not any([Decimal(r[j])for _,j in names]==list(map(Decimal,seq)) for r in rows):
                    return '所列对象与逐列数值不能在同一记录对应，空白不能当作零'
    if re.search(r'(?:空白|未列|未填|缺测).{0,10}(?:按零|按0|视为零|为0)',line) and not re.search('不能|不得|不可|不宜',line):
        return '缺测不能当作零'
    for _,j in names:
        val=head[j]
        if not re.search('水道|河段|断面|路段|机组|车间|工区|站点|厂区|分区',val):continue
        segment=line.split(compact(val),1)[1].split('，')[0]
        for v in amounts(segment):
            if v<1000 or 1900<=v<=2100:continue
            hits={col for r in grid[1:] for col,a in enumerate(r)if num(a) and Decimal(a)==v}
            if len(hits)==1 and j not in hits and '分别'not in line:return '同名列与特征数值错位'
    return ''

class RowIndex:
    def __init__(self,p):
        self.items={x['id']:x for x in p['items'] if x['kind']=='table'}
        self.rows={};self.words={}
        for k,x in self.items.items():
            rows=[' '.join(row)for row in expanded_rows(x)]
            self.rows[k]=[amounts(s)for s in rows]
            self.words[k]=[terms(s) for s in rows]

    def match(self,ids,line):
        values=amounts(line)
        if not values:return None
        terms_in_text=terms(line)
        candidates=[]
        for k in ids:
            if k not in self.rows:continue
            for j,nums in enumerate(self.rows[k]):
                if values<=nums:
                    overlap=len(terms_in_text&self.words[k][j])
                    candidates.append((1,overlap,k,j+1))
        if not candidates:return None
        candidates.sort(reverse=True)
        if len(candidates)>1 and candidates[0][1]==candidates[1][1]:return None
        return candidates[0]
