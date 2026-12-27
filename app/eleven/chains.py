"""Join independent chapters by exact values only. A matching key is a hypothesis."""
from collections import defaultdict
import re
from studio.rows import expanded_rows
from eleven.relations import clean
from atlas.claims import sentences
from ten.author import screen,invoke,RULES
from ten.arbitration import unsupported,examine
from ten.polish import SUPPRESS
from ten.run import progress
from studio.store import read,save

def paths(edges,idx):
    found=defaultdict(dict)
    for edge in edges:
        w=edge['object']
        for end in edge['ends']:
            if not end['exact']:continue
            x=idx[end['k']]
            if re.search('电话|通讯|联系|成员情况',x['title']) or '电话' in str(x['grid'][0]):continue
            if w!=clean(expanded_rows(x)[end['row']-1][end['col']-1]):continue
            chapter=x['chapter']
            prev=found[w].get(chapter)
            if not prev or end['col']<prev['col']:found[w][chapter]=end
    ordered=sorted(found.items(),key=lambda item:-len(item[1]))
    seen=set()
    for w,ends in ordered:
        if len(ends)<3:continue
        route=[ends[n] for n in sorted(ends)]
        key=tuple(z['k']for z in route)
        if key in seen:continue
        seen.add(key)
        if len(route)>4:route=[route[0],*route[-3:]]
        yield dict(object=w,ends=route)

def describe(path,idx,cap=550):
    parts=[]
    for z in path['ends']:
        x=idx[z['k']]
        grid=expanded_rows(x)
        row=grid[z['row']-1]
        cells=[a+'＝'+v for a,v in zip(grid[0],row) if v and v!='同左']
        line='，'.join(cells)
        if len(line)>cap:
            line='，'.join(sorted(cells,key=lambda v:(path['object'] not in clean(v),len(v))))[:cap]+'（摘录）'
        parts.append(x['title']+'｜'+line)
    return '\n'.join(v.replace('\n','') for v in parts)

def supports(answer,path,idx):
    from ten.knowledge import grams
    obj=path['object']
    if obj not in clean(answer):return False
    tokens=grams(answer)-grams(obj)
    sources=[grams(line)-grams(obj) for line in describe(path,idx).splitlines() if line]
    # Require distinct anchors from three sources. Shared terms alone do not establish a link.
    hits=0
    for i,current in enumerate(sources):
        other=set().union(*(s for j,s in enumerate(sources) if i!=j))
        if tokens & (current-other):hits+=1
    return hits>=3

def evaluate(f,p,r,idx):
    paths_in=list(paths(read(f,'network'),idx))
    out=[]
    for pos in range(0,len(paths_in),3):
        batch=paths_in[pos:pos+3]
        progress(f,'跨章核对','核对同名记录的用途和边界',current=pos+1,count=len(paths_in))
        inputs={f'link{i}':describe(x,idx) for i,x in enumerate(batch)}
        tasks='\n\n'.join(f"link{i} 对象：{x['object']}\n{inputs['link'+str(i)]}" for i,x in enumerate(batch))
        prompt=f"""为《{p['name']}》的综合评价撰写分对象的跨章节研判。{RULES}
每组独立作答，先写明对象全称，使用每一行中特有的工序、现象或字段。分析至少三处不同来源如何互相约束，指出对实施顺序、监测或方案选择的实际影响，给出排除另一种解释的可观察条件。两段独立短句。不重复前文常识，不做表格转述，不讨论编号或证据条数，不得补充数字、地名、责任单位。不同假设不可视为连续观测。如果同名但含义无关，或不足以讨论，答“不关联”。
{tasks}"""
        result=invoke(f,'跨章综合',prompt,list(inputs),2500,'跨章综合')
        for i,path in enumerate(batch):
            key='link'+str(i);base=inputs[key]
            path['body']=[];path['reasons']=[]
            text=result[key]
            if '不关联' in text or not supports(text,path,idx):
                path['reasons'].append('未建立三个来源的差异化联系')
            else:
                lines=screen(text,base,path['reasons'])
                flat=[s for para in lines for s in sentences(para)]
                contextual=re.sub(r'\s+','',base)
                fails=examine(f,dict(ids=[a['k']for a in path['ends']],source=base),idx,flat) if flat else {}
                retained=[]
                for n,line in enumerate(flat,1):
                    why=fails.get(str(n)) or unsupported(line,contextual) or next((v for exp,v in SUPPRESS if re.search(exp,line)),'')
                    if why:path['reasons'].append(dict(text=line,reason=why))
                    else:retained.append(line)
                if supports(''.join(retained),path,idx):
                    path['body']=[s for para in lines if (s:=''.join(t for t in sentences(para) if t in retained))]
            out.append(path)
        save(f,'chains',out)
    return out
