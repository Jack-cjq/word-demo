"""Final checks on prose. Changes require named evidence, no inferred spatial coordinates."""
import re
from decimal import Decimal as D
from collections import defaultdict
from atlas.claims import sentences
from studio.rows import expanded_rows
from fourteen.consistency import check_text
from fourteen.proofs import derive
from settings import check

def evidence(k,rows,cols):
    return dict(k=k,rows=rows,columns=cols)

def positions(t,grid):
    header=grid[0]
    if not all(header.count(w)==1 for w in ('保护目标','可能性','敏感程度')):return
    a,b,c=[header.index(v)for v in ('保护目标','可能性','敏感程度')]
    for i,row in enumerate(grid[1:],2):
        m=re.search(r'工程位于(取水口|保护区|目标)(上游|下游|对岸)(?:[。，、]|$)',row[b])
        if not m or len(row[a])<4 or not row[c]:continue
        yield row[a],m[2],f'{row[a]}对应的工程位于{m[1]}{m[2]}，表列敏感程度为{row[c]}。',evidence(t['id'],[i],[a+1,b+1,c+1])

def correction(line,items,registry,challenged):
    if re.search(r'避免编造|切勿把|不得编造|务必核对|反证审查员|不要虚构|^基准对照不证明连续趋势，计划转运|(?:unit[A-Z]|核查建议)[：:]',line):
        return '写作要求不入稿','',[]
    if re.search('证实.{0,24}中间年度',line) and re.search('合计|代表年',line):
        return '非连续年份不足以确认累计口径',re.sub('证实.*?中间年度[^。，；]*','，应查明合计是否包含中间年度',line).replace('，，','，'),[]
    for name,records in registry.items():
        if len(records)!=1 or not any(t['id']==records[0][2]['k'] for t,_ in items):continue
        direction,message,ref=records[0]
        match=re.search(re.escape(name)+r'位于(?:疏浚|施工|建设)?工程(上游|下游)',line)
        if match and match[1]==direction:
            return '工程与保护目标主客关系颠倒',message,[ref]
    if not re.search(r'各\d|[升降增减]至|投资均|分别减少|下游|减少|上游',line):return
    for t,grid in items:
        k=t['id']
        for m in re.finditer(r'(?:由|从)([+-]?\d+(?:\.\d+)?)(升至|降至|增至|减至)([+-]?\d+(?:\.\d+)?)',line):
            x,word,y=m.groups()
            if D(x)==D(y) or (D(x)<D(y))==(word in ('升至','增至')):continue
            rows=[(j,row)for j,row in enumerate(grid,1) if x in row and y in row and row.index(x)<row.index(y)]
            if len(rows)!=1:continue
            i,row=rows[0]
            corrected=line[:m.start(2)]+('升至' if D(x)<D(y) else '降至')+line[m.end(2):]
            return '升降用词与同一原行两端数值相反',corrected,[evidence(k,[i],[row.index(x)+1,row.index(y)+1])]
        for a,b,c,d in t['merges']:
            if a!=c or d<=b or b<2:continue
            val=grid[b-1][a-1]
            ref=evidence(k,[b,d],[a])
            if re.fullmatch(r'\d+(?:\.\d+)?',val) and re.search('投资|费用|金额',grid[0][a-1]):
                pattern=r'(?:各|均为)'+re.escape(val)+'万元'
                if re.search(pattern,line):
                    return '合并金额仅计一次，不能解释为逐项金额',re.sub(pattern,'按合并栏列为'+val+'万元，分项金额须另核',line),[ref]
            if len(val)>8 and '减少' in val and '减少'in line and '调整'in line and '调整'in grid[0][a-1]:
                nums=re.findall(r'\d+(?:\.\d+)?',val)
                if len(nums)<2 or not all(z in line for z in nums):continue
                names=[grid[i-1][0].split('：')[0] for i in range(b,d+1)]
                if not any(len(n)>=4 and n in line for n in names):continue
                change=re.split('，减少',line)[0]
                if change==line:continue
                return '跨行合并调整量不可分别归给单一对象',change+'。',[ref]
        if line not in challenged:continue
        if '监测'in t['title'] and '下游'in line:
            for j,row in enumerate(grid[1:],2):
                for i,cell in enumerate(row):
                    if i==0 or len(row[i-1])<4 or row[i-1] not in line or cell.count('上游')<2 or '下游'in cell:continue
                    if not re.search(r'下游\d+(?:\.\d+)?(?:km|m)',line):continue
                    prior='，'.join(line.split('，')[:-1])+'。' if '，' in line and row[i-1] in line.split('，')[-1] else ''
                    return '监测方向在原表中重复，不能改写为另一方向',prior+row[i-1]+'的点位说明两处均标为上游。布点前须对照断面图核实方向与距离，明确下游控制断面。',[evidence(k,[j],[i,i+1])]

def price_refs(tables,stats):
    """Only target explicitly reported, independently recomputed multiplication mismatches."""
    from ten.checks import num
    result=defaultdict(list)
    for k,entries in stats.items():
        for fact in entries:
            if fact['method']!='数量乘同币种单价，逐行对照金额':continue
            t,rows=tables[k]
            for i in fact['rows']:
                quantity,price,amount=[rows[i-1][j-1] for j in fact['columns']]
                if not all(num(v)for v in (quantity,price,amount)) or D(quantity)*D(price)==D(amount):continue
                if f'第{i}行' not in fact['text']:continue
                result[i].append((t['title'],price,amount,evidence(k,[i],fact['columns'])))
    return result

def cost_correction(line,found,tables):
    m=re.search(r'第(\d+)行',line)
    if not m or not re.search('偏差|核算|金额|单价',line):return
    i=int(m[1])
    if len(found.get(i,()))!=1:return
    name,price,amount,ref=found[i][0]
    if name in line:return
    target='《'+name+'》'
    mismatch=next((t['title'] for t,_ in tables.values() if len(t['title'])>=4 and t['title']+'中'+m[0] in line),None)
    if mismatch:
        other=next(g for t,g in tables.values() if t['title']==mismatch)
        if i<=len(other):
            row=other[i-1]
            if all(j<=len(row) and row[j-1].strip() for j in ref['columns']):return
        replacement=line.replace(mismatch+'中'+m[0],target+'中'+m[0])
    elif price in line and amount in line and '单价' in line:
        replacement=re.sub(r'^(需核实|需复核|应查明)[^，。；]{2,40}中第',lambda m:m[1]+target+'中第',line)
        if replacement==line:return
    else:return
    return '分项复核与摘要行号须归属同一资料',replacement,[ref]

def monthly(line,table):
    """Compare series with one labelled period column per month. Exclude annual means."""
    from ten.checks import num
    t,rows=table
    if rows[0][0] not in ('月','月份') or '月' not in line:return
    headers=[s.removesuffix('月') for s in rows[0]]
    if not all(headers.count(str(i))==1 for i in range(1,13)):return
    cols=[headers.index(str(i)) for i in range(1,13)]
    ids=[(j,row) for j,row in enumerate(rows[1:],2) if len(row[0])>=2 and row[0] in line
         and all(num(row[i]) for i in cols)]
    if len(ids)!=2:return
    (a,x),(b,y)=sorted(ids,key=lambda v:line.index(v[1][0]))
    if x[0]==y[0]:return
    hit=re.search(re.escape(x[0])+r'在([0-9、至～\-]+)月(高于|低于)'+re.escape(y[0]),line)
    if not hit:return
    selected=set()
    for part in hit[1].split('、'):
        seq=re.split('至|～|-',part)
        if len(seq)>2 or any(v not in headers or not v.isdecimal() or not 1<=int(v)<=12 for v in seq):return
        selected.update(range(int(seq[0]),int(seq[-1])+1))
    delta={j+1:D(x[col])-D(y[col]) for j,col in enumerate(cols)}
    if all(delta[j]*(1 if hit[2]=='高于' else -1)>0 for j in selected):return
    groups=[('高于',lambda n:n>0),('低于',lambda n:n<0),('等于',lambda n:n==0)]
    parts=[]
    for direction,predicate in groups:
        months=[str(m) for m,d in delta.items() if predicate(d)]
        if months:parts.append('、'.join(months)+'月'+direction+y[0])
    result='按《'+t['title']+'》列示精度，'+x[0]+'在'+'，'.join(parts)+'。'
    return '逐月对照同表两行，按各月差值重新分组',result,[evidence(t['id'],[a,b],[1,*[j+1 for j in cols]])]

def apply(p,r):
    if r.get('publicationVersion')=='v14.7':return
    from fourteen.conditions import restore
    restore(p,r)
    from fourteen.assumptions import screen
    if r.get('publicationVersion') not in ('v14.4','v14.5','v14.6'):screen(p,r)
    prior=bool(r.get('publicationVersion'))
    check_text(p,r)
    tables={t['id']:(t,expanded_rows(t))for t in p['items']if t['kind']=='table'}
    registry=defaultdict(list)
    for t,grid in tables.values():
        for name,*rest in positions(t,grid):registry[name].append(rest)
    issues={a['line'] for a in r['audits'] if a['decision']=='冲突'}
    published=set()
    prices=price_refs(tables,r['stats'])
    for node in r['nodes']:
        if node['proof'] or node.get('edited'):continue
        scope=[tables[k] for k in node['ids'] if k in tables]
        revised=[]
        spatial=False
        ambiguous=False
        for part in node['body']:
            keep=[]
            for line in sentences(part):
                edit=monthly(line,scope[0]) if len(scope)==1 else None
                if not edit and not prior:
                    edit=cost_correction(line,prices,tables) or correction(line,scope,registry,issues)
                if ambiguous and re.search('均设置.{0,10}上下游',line):
                    edit=('监测方位需复核',re.sub('均设置.{0,10}上下游','均设置',line),ambiguous)
                if spatial and re.search('逆流|上游位置|若采信前者|应修正为',line):
                    edit=('原判断依赖已纠正的位置关系','',spatial)
                if not edit:
                    keep.append(line)
                    continue
                why,new,proof=edit
                if why.startswith('监测方向在原表中重复'):ambiguous=proof
                if why=='工程与保护目标主客关系颠倒':
                    spatial=proof
                    if new in published:
                        new='当事故源位于保护目标上游时，应按顺流迁移情景核对预警时间和现场处置时间。敏感程度分级不得直接解释为事故概率。'
                elif not proof and new in published:new=''
                if new:
                    check(not correction(new,scope,registry,issues),'修订后仍存在争议 '+node['code'])
                    published.add(new)
                    keep.append(new)
                    for ref in proof:
                        if ref['k'] not in node['ids']:node['ids']=[*node['ids'],ref['k']]
                r['arbitrations'].append(dict(code=node['code'],line=line,why=why,result='复算修订' if new else '撤回',
                                              replacement=new,evidence=proof))
                r['veto'].append(dict(code=node['code'],line=line,reason=why))
            if keep:revised.append(''.join(keep))
        check(revised or node.get('container'),'终审后本节需要补充依据 '+node['code'])
        node['body']=revised
    r['publicationVersion']='v14.7'
    if prior:return
    r['publication14']=[]
    for item in derive(p):
        target=next((n for n in r['nodes']if n['proof'] and item['k'] in n['ids']),None)
        if target is None or target.get('edited'):continue
        item['code']=target['code']
        r['publication14'].append(item)
        target['body'].append(item['text'])
