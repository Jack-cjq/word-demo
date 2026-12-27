"""Reconstruct citations from the ordered asset tree after every revision."""
import re
from collections import Counter,defaultdict
from atlas.claims import sentences,amounts,terms
from studio.rows import expanded_rows
from settings import check

def labels(p,nodes):
    by={x['id']:x for x in p['items']}
    counts=Counter()
    result={}
    for n in nodes:
        if n['level']==1:chapter=n['code']
        for k in n['assets']:
            kind='表'if by[k]['kind']=='table' else '图'
            counts[chapter,kind]+=1
            result[k]=kind+chapter+'-'+str(counts[chapter,kind])
    check(len(result)==len(by),'引用清单与项目资料数不一致')
    return result

def locate(p,r):
    names=labels(p,r['nodes'])
    src={};objects=defaultdict(set)
    for x in p['items']:
        if x['kind']!='table':continue
        k=x['id']
        src[k]=[]
        for i,row in enumerate(expanded_rows(x),1):
            if i<2:continue
            text=' '.join(row)
            src[k].append((i,terms(text),amounts(text)))
            for w in row[:3]:
                if 3<=len(w)<=19 and re.fullmatch('[一-龥]{3,19}',w) and not re.search('分析|范围|类型|名称|时间|情况|项目|合计|小计|调查|工况|类别|编号|因素|监测项目|要求|单位|频次|序号|时期|阶段|地点',w):
                    objects[w].add(k)
    shared={w:v for w,v in objects.items() if 2<=len(v)<=9}
    allrefs=[]
    for n in r['nodes']:
        n['citations']=[]
        if n.get('edited') or n.get('proof') or not n['ids']:continue
        if n.get('route') and n['body']:
            keys=[e['k']for e in n['route']]
            entry=dict(index=len(n['body'])-1,keys=keys,labels=[names[k] for k in keys],rows=[e['row']for e in n['route']])
            n['citations'].append(entry)
            allrefs.append(dict(code=n['code'],**entry))
            continue
        ids=set(n['ids'])&set(src)
        if not ids:continue
        for j,para in enumerate(n['body']):
            refs={}
            if len(n['ids'])==1 and n['level']==3:
                if j==0:refs[n['ids'][0]]=0
            else:
                for line in sentences(para):
                    vals=amounts(line)
                    if not vals:continue
                    ww=terms(line)
                    scores=sorted([(len(ww&words),k,row) for k in ids for row,words,nums in src[k] if vals<=nums],reverse=True)
                    if scores and scores[0][0]>=2 and (len(scores)==1 or scores[0][0]>scores[1][0]):
                        _,k,row=scores[0]
                        refs[k]=row
                if len(refs)<2:
                    for obj in sorted(shared,key=len,reverse=True):
                        if obj not in para:continue
                        relevant=sorted(shared[obj]&ids,key=lambda k:names[k])
                        if len(relevant)!=2:continue
                        for k in relevant:refs.setdefault(k,0)
                        break
            if refs:
                keys=list(refs)[:3]
                entry=dict(index=j,labels=[names[k]for k in keys],keys=keys,rows=[refs[k] for k in keys])
                n['citations'].append(entry)
                allrefs.append(dict(code=n['code'],**entry))
    r['citations']=allrefs
    r['labels']=names

def annotated(n):
    result=n['body'][:]
    for entry in n.get('citations',[]):
        j=entry['index']
        result[j]=result[j].removesuffix('。')+'（参见'+'、'.join(entry['labels'])+'）。'
    return result
