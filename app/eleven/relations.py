"""Build a sparse graph from exact object mentions, with two source coordinates per edge."""
from collections import defaultdict
import re
from studio.rows import expanded_rows

GENERIC=re.compile(r'^(?:多年平均|水生生态$|陆生生态$|对.+进行|合计|全部|总计|小计|其他|其它|合成|拟建|沿线|全线|运行|运营|施工|建设|设计|环境|主要|自然|平均|最大|最小|水环境|声环境|生态环境|地表水|监测|控制|预测|本工程|单位|备注|现状|规划|调查|工程|正常|环保|评价|本项目)|名称|编号|情况|限值|标准|方案|要求|位置$|项目$|阶段|时段|排放量|保护措施|日期|频次|联系人|电话|人员|有限公司|同左|类别|序号|指标|范围|[年月日]$|^.{1,3}期$')
def clean(s):return re.sub(r'\s+','',s)
def specific(w):
    return (re.fullmatch(r'[\u4e00-\u9fffA-Za-z0-9·-]{3,22}|[A-Z]{1,4}\d+\+\d+',w)
            and (re.search('[一-龥]{2}',w) or re.match('[A-Z]{1,4}[0-9]',w)) and not GENERIC.search(w))

def graph(p):
    tables={x['id']:x for x in p['items'] if x['kind']=='table'}
    index=defaultdict(lambda:defaultdict(list))
    lines={}
    for k,x in tables.items():
        rows=expanded_rows(x)
        for i,row in enumerate(rows[1:],2):
            cells=list(map(clean,row))
            lines[k,i]=cells
            for j,w in enumerate(cells[:5]):
                if specific(w) and w not in rows[0] and w not in cells[:j]:
                    index[w][k].append((i,j+1,True))
    # Longer place names and equipment labels may occur in narrative fields.
    mention=[re.escape(w) for w in sorted(index,key=lambda w:(-len(w),w)) if len(w)>=4 and re.search('[一-龥]',w)]
    if mention:
        pattern=re.compile('|'.join(mention))
        for (k,i),row in lines.items():
            for j,cell in enumerate(row,1):
                if len(cell)>420:continue
                for w in pattern.findall(cell):
                    if w!=cell and k not in index[w]:
                        index[w][k].append((i,j,False))
    edges=defaultdict(list)
    for w,hits in index.items():
        if not 2<=len(hits)<=18:continue
        for a,va in hits.items():
            for b,vb in hits.items():
                if int(a)>=int(b) or tables[a]['chapter']==tables[b]['chapter']:continue
                i,j,x=va[0];n,m,y=vb[0]
                if not (x or y):continue
                score=5*(x+y)+min(9,len(w))+2*(j<=2)+2*(m<=2)-len(hits)/3
                edges[a,b].append(dict(object=w,score=round(score,2),ends=[
                    dict(k=a,row=i,col=j,exact=x),dict(k=b,row=n,col=m,exact=y)]))
    return sorted([max(v,key=lambda e:e['score']) for v in edges.values()],key=lambda e:-e['score'])

def assign(p,edges):
    selected={};seen=set();counts=defaultdict(int)
    candidates={g['code']:[e for e in edges if any(z['k'] in g['ids'] for z in e['ends'])] for g in p['plan']}
    for code,opts in sorted(candidates.items(),key=lambda a:len(a[1])):
        viable=[e for e in opts if pair(e) not in seen]
        if not viable:continue
        edge=max(viable,key=lambda e:e['score']-counts[e['object']]*7)
        selected[code]=edge
        seen.add(pair(edge));counts[edge['object']]+=1
    return selected

def pair(edge):return tuple(z['k'] for z in edge['ends'])

def evidence(edge,idx):
    parts=[]
    for z in edge['ends']:
        t=idx[z['k']]
        grid=expanded_rows(t)
        row=grid[z['row']-1]
        fields=[f"{a}＝{v}" for a,v in zip(grid[0],row) if v]
        text='，'.join(fields)
        if len(text)>780:
            text='，'.join(v for v in fields if len(v)<180 or edge['object'] in v)[:780]
        parts.append('《'+t['title']+'》：'+text)
    return '\n'.join(parts)
