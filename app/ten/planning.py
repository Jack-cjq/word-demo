"""Interpret project activities, reconcile evidence, plan a variable outline."""
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path
from uuid import uuid4
import re
from ten.catalog import CHAPTERS,TOPICS,PROFILES
from settings import check
from studio.intake import collect
from studio.store import read,save
from studio.rows import expanded_rows

ROOT=Path('/data/ten')
COMMON=['评价标准与范围','敏感目标','建设规模与布置','方案比较','环境质量调查','环境影响分析',
        '风险识别','保护措施与投入','监测安排','公众参与','验收条件']

def detect(p):
    name,brief=p['name'],p['brief']
    data=' '.join(x['title']+' '+' '.join(x['grid'][0] if 'grid'in x else []) for x in p['items'])
    result=[]
    for k,v in PROFILES.items():
        if k=='general':continue
        ident=[w for w in v['assets'] if w in name]
        matches=[w for w in v['signals']+v['assets'] if w in data]
        words=[w for w in v['signals']+v['assets'] if w in brief]
        near=max(((name.rfind(w)+len(w))/len(name) for w in ident),default=0)
        score=(7+near*9 if ident else 0)+min(5,len(words)*2)+min(6,len(matches)*1.6)
        if score:result.append(dict(key=k,score=round(score,2),title=ident,brief=words,data=matches))
    result.sort(key=lambda x:-x['score'])
    return result

def understand(p,choice):
    ranked=detect(p)
    top=ranked[0] if ranked else None
    kind=top['key'] if top and top['score']>=4 else 'general'
    check(choice=='auto' or choice in PROFILES,'未知行业')
    p['auto']=kind
    if choice!='auto':kind=choice
    p.update(choice=choice,profile=kind,industry=PROFILES[kind]['label'],ranking=ranked,
             confirm=choice=='auto' and (kind=='general' or
                 len(ranked)>1 and ranked[0]['score']-ranked[1]['score']<2.5))
    p['related']=[m['key']for m in ranked if m['key']!=kind and m['score']>=6 and len(m['data'])>=2]
    context=p['name']+p['brief']+' '.join(x['title']for x in p['items'])
    p['locations']=list(dict.fromkeys(re.findall(r'北京|天津|河北|山西|内蒙古|辽宁|吉林|黑龙江|上海|江苏|浙江|安徽|福建|江西|山东|河南|湖北|湖南|广东|广西|海南|重庆|四川|贵州|云南|西藏|陕西|甘肃|青海|宁夏|新疆',context)))
    p['stages']=[w for w in ('新建','扩建','改建','改扩建','整治','施工','运营','运行','退役','改造')if w in context]
    if p.get('scope'):p['stages']=p['scope']
    p['actions']=[w for w in dict.fromkeys(PROFILES[kind]['signals']+[w for k in p['related'] for w in PROFILES[k]['signals']]) if w in context]

def topic(x,priorities):
    header=' '.join(x['grid'][0])
    matches=[]
    for name,t in TOPICS.items():
        hit=[w for w in t['words'] if w in x['title']]
        head=[w for w in t['words'] if w in header]
        if hit or head:
            score=(8+min(5,max(map(len,hit))) if hit else 0)+.3*min(len(head),2)+.4*int(name in priorities)
            if name in ('建设安排','建设规模与布置','环境质量调查') and hit and max(map(len,hit))==2:score-=1.5
            if name in ('监测安排','验收条件','应急保障','保护区域与补偿','风险识别') and hit:score+=2
            if name=='评价标准与范围' and '标准'in hit and '危险'in x['title']:score-=4
            if name=='评价标准与范围' and '标准'in hit and '危险'not in x['title']:score+=4
            if hit and name=='建设规模与布置' and all(w in ['工程','参数','方案','设计','设施'] for w in hit):score-=3
            matches.append((score,name,hit or head))
    if not matches:return '',[]
    _,name,words=max(matches,key=lambda a:a[0])
    return name,words

def check_fields(tables,fields):
    # A header alone is not a populated field. Check cells below the matched label.
    found={}
    for f in fields:
        for x in tables:
            g=expanded_rows(x)
            for i,row in enumerate(g[:2]):
                for j,val in enumerate(row):
                    if any(word in val for word in f.split('/')) and any(r[j].strip() not in ('','-','—','同左') for r in g[i+1:]):
                        found[f]=[x['id'],i+1,j+1]
    return found

def configure(p,choice='auto',moves=None):
    understand(p,choice)
    priority=PROFILES[p['profile']]['topics']
    tabs=[x for x in p['items'] if x['kind']=='table']
    ids={a['id']for a in tabs}
    moves=moves or {}
    check(set(moves)<=ids and all(v in TOPICS for v in moves.values()),'专题分配无效')
    groups=defaultdict(list)
    for x in tabs:
        name,hits=topic(x,priority)
        name=moves.get(x['id'],name)
        x.update(topic=name,hits=hits,media=[],chapter=0)
        if name:groups[name].append(x)
    p['moves']=moves
    p['pending']=[x['id']for x in tabs if not x['topic']]
    p['needs']=[]
    for name in dict.fromkeys(COMMON+priority+list(groups)):
        spec=TOPICS[name]
        matched=list(groups[name])
        if not matched and name=='环境影响分析':
            matched=[x for x in tabs if x['topic'] and TOPICS[x['topic']]['chapter']in ('hydro','impacts','wild','electric')]
        fields=spec['fields']
        found=check_fields(matched,fields)
        miss=[a for a in fields if a not in found]
        p['needs'].append(dict(name=name,fields=fields,found=found,missing=miss,ids=[x['id']for x in matched],
            status='核实适用性' if not matched and name=='公众参与' else '缺资料' if not matched else '核对字段' if miss else '已定位'))
    outline=[];plan=[]
    for cat,label in CHAPTERS.items():
        names=[n for n in TOPICS if groups[n] and TOPICS[n]['chapter']==cat]
        if not names:continue
        number=len(outline)+1
        outline.append(dict(number=number,key=cat,title=label))
        seq=0
        for n in names:
            parts=[]
            for x in groups[n]:
                cost=sum(len(''.join(r))for r in x['grid'])
                if not parts or len(parts[-1])>=5 or size+cost>19500:
                    parts.append([]);size=0
                size+=cost;parts[-1].append(x)
                x['chapter']=number
            for batch in parts:
                seq+=1
                title=n if len(parts)==1 else n+'（'+re.sub(r'统计表$|一览表$|情况表$','',batch[0]['title'].split(' 单位')[0])[:23]+'）'
                plan.append(dict(code=f'{number}.{seq}',chapter=number,topic=n,title=title,ids=[x['id'] for x in batch]))
    for x in p['items']:
        if x['kind']=='table':continue
        def score(t):
            return SequenceMatcher(None,x['title'],t['title']).ratio()+.18*sum(w in x['title'] for w in t['hits'])
        owner=max(tabs,key=score)
        owner['media'].append(x['id'])
        x.update(anchor=owner['id'],chapter=owner['chapter'],topic=owner['topic'],confidence=round(score(owner),3))
    p.update(outline=outline,plan=plan)
    return p

def create(files,choice='auto',*,edition=10):
    root=ROOT/uuid4().hex
    root.mkdir(parents=True)
    p=collect(root,files)
    p.pop('chapters',None)
    p.update(edition=edition,id=root.name,revision=1)
    configure(p,choice)
    save(root,'project',p)
    save(root,'status',dict(phase='draft',stage='核对目录',done=0,total=0,message='请确认工程类型与资料缺口'))
    return root
