"""Publish the same ordered, editable evidence tree to web and DOCX."""
import re,time
from collections import Counter
from studio.store import read,save
from atlas.claims import sentences,reason,numbers,amounts
from ten.alignment import RowIndex
from ten.arbitration import inspect,unsupported
from ten.checks import metrics
from settings import check

def build(p,r):
    nodes=[]
    index={x['id']:x for x in p['items']}
    def put(code,title,body,ids=(),assets=(),refs=(),proof=False):
        n=dict(code=code,title=title,uid=str(len(nodes)+1),level=1+code.count('.'),body=body,ids=list(ids),
               assets=list(assets),refs=list(refs),proof=proof)
        nodes.append(n)
        return n
    top=r['overview']['parts']
    refs=r['research']['sources']
    put('0','概述',top['background'],refs=[x['id'] for x in refs])
    put('0.1','评价重点与技术思路',top['issues'])
    put('0.2','主要政策与技术依据',[f"〔{i}〕{x['agency']}《{x['name']}》"+('（'+x['number']+'）' if x['number'] else '')+'。'+x['meaning'] for i,x in enumerate(refs,1)],refs=[x['id']for x in refs],proof=True)
    for c in p['outline']:
        key=str(c['number'])
        ch=r['chapters'][key]['parts']
        groups=[g for g in r['groups']if g['chapter']==c['number']]
        ids=[k for g in groups for k in g['ids']]
        put(key,c['title'],ch['lead'],ids)
        for g in groups:
            code=g['code']
            part=g['parts']
            extra=[x['k']for x in g['links'][:2]]
            links=g['ids']+extra
            cites=[v['key']for v in r['research']['matches'][code] if not v['book']]
            label=g['title']
            if label.startswith(g['topic']+'（'):
                label=g['topic']+'（'+re.sub(r'统计表$|一览表$|情况表$','',index[g['ids'][0]]['title'].split(' 单位')[0])+'）'
            put(code,label,part['synthesis'],links,refs=cites)
            for j,k in enumerate(g['ids'],1):
                x=index[k];sub=code+'.'+str(j)
                tables=[k]+x['media']
                lines=[s['text'] for s in r['stats'][k] if s['text'] not in g['units'][k]]
                if lines:
                    put(sub,x['title'],g['units'][k],[k])
                    put(sub+'.1','分项核算与数据口径',lines,[k],tables,proof=True)
                else:put(sub,x['title'],g['units'][k],[k],tables,proof=k in g.get('calculated',[]))
                charts=[a for a in x['media'] if r['stats'].get(a)]
                if charts:
                    plot=['《'+index[t]['title']+'》中，'+''.join(v['text']for v in r['stats'][t])for t in charts]
                    put(sub+('.2'if lines else '.1'),'图示序列的变化范围',plot,charts,proof=True)
            offset=len(g['ids'])
            for title,field in [('关联条件与影响分析','effect'),('判断边界与核实要求','action')]:
                if part[field]:
                    offset+=1
                    put(code+'.'+str(offset),g.get('question',title) if field=='effect' else title,part[field],links,refs=cites)
            if part.get('challenge'):
                offset+=1
                put(code+'.'+str(offset),g['second'],part['challenge'],g['ids'],refs=cites)
            if part.get('bridge'):
                from eleven.relations import pair
                path=g['edge']
                obj=put(code+'.'+str(offset+1),path['object']+'的关联条件',part['bridge'],pair(path))
                obj['route']=path['ends']
        if ch['judgment']:put(key+'.'+str(len(groups)+1),'综合研判',ch['judgment'],ids)
    close=str(len(p['outline'])+1)
    put(close,'综合评价结论',top['conclusion'])
    put(close+'.1','评价前提及后续工作',top['limits'])
    routes=[v for v in r.get('chains',[]) if v['body']]
    if routes:
        put(close+'.2','重点对象的综合判别',[])['container']=True
        for j,v in enumerate(routes,1):
            obj=put(close+'.2.'+str(j),v['object'],v['body'],[e['k']for e in v['ends']])
            obj['route']=v['ends']
    gaps=[a['name']+'（'+a['status']+'）'+('。需核对'+ '、'.join(a['missing']) if a['missing'] else '')+'。' for a in p['needs'] if a['status']!='已定位']
    if gaps:put(close+('.3' if routes else '.2'),'待核事项及评价边界',['以下项目根据资料名称与表头初步识别，须回查原件及实际适用范围。']+gaps,proof=True)
    check(Counter(k for n in nodes for k in n['assets'])==Counter(index.keys()),'图表未唯一覆盖')
    return nodes

def assess(p,r):
    records=RowIndex(p)
    idx={x['id']:x for x in p['items']}
    trace=[];open_items=[];seen=set();count=0
    for n in r['nodes']:
        if n['proof']:continue
        ids=n['ids'] or list(records.items)
        available=set().union(*(v for k in ids for v in records.rows.get(k,[])))
        available.update(amounts(p['name']+p['brief']+''.join(v['name']+v['number']+v['date'] for v in r['research']['sources'])))
        for k in ids:available.update(amounts(idx[k]['title']+''.join(v['text']for v in r['stats'].get(k,[]))))
        if not n['body'] and not n.get('container'):open_items.append(dict(code=n['code'],reason='审查后正文需重写',line=n['title']))
        for line in sentences('\n'.join(n['body'])):
            count+=1
            msg=''
            if line in seen and len(line)>24:msg='跨节重复'
            seen.add(line)
            if amounts(line):
                match=records.match(ids,line)
                if match and match[0]:
                    trace.append(dict(code=n['code'],line=line,k=match[2],row=match[3]))
                elif amounts(line)-available:msg='数值或符号未对应，请核实'
                else:msg='需跨行或查文件复核'
            if msg:open_items.append(dict(code=n['code'],reason=msg,line=line))
    return dict(trace=trace,issues=open_items,sentences=count,missing=sum(v['status']!='已定位' for v in p['needs']),
                chars=sum(len(re.sub(r'\s+','',''.join(n['body'])))for n in r['nodes']),
                excluded=len(r['veto']),checks=sum(map(len,r['stats'].values())),reviewed=len(r['groups']))

def store(f,p,r):
    from ten.references import locate
    locate(p,r)
    r['quality']=assess(p,r)
    if p.get('edition') in (11,12,13,14,15):
        from eleven.validation import validate
        validate(p,r)
        if p['edition'] in (12,13,14,15):
            from twelve.planner import audit_graph
            audit_graph(p,r)
            if p['edition'] in (13,14,15):
                from thirteen.audit import assess_questions
                assess_questions(p,r)
    if p.get('edition') in (14,15):
        from fourteen.evidence import index
        index(p,r)
        if p['edition']==15:
            from fifteen.review import audit
            audit(p,r)
    save(f,'report-'+str(r['revision']),r)
    save(f,'output',r)

def publish(f,p,r):
    for x in p['items']:
        if x['kind']=='image':continue
        k=x['id']
        if x['kind']=='table':
            seq=[i for a,b in r['spans'][k]for i in range(a,b+1)]
            check(seq==list(range(1,len(x['grid'])+1)),'首读覆盖不完整 '+k)
        r['stats'].setdefault(k,[]).extend(metrics(x))
    if p.get('edition')==11:
        from eleven.recheck import reconcile
        reconcile(f,p,r)
    prior=[]
    if p.get('edition')==11:
        from eleven.sequence import screen_state
        prior=screen_state(r,p)
    r['veto']=prior+inspect(f,p,r)
    if p.get('edition')==11:
        from eleven.repair import refill
        from eleven.chains import evaluate
        idx={x['id']:x for x in p['items']}
        refill(f,p,r,idx)
        r['chains']=evaluate(f,p,r,idx)
        save(f,'reviewed',r)
    finish(f,p,r)

def finish(f,p,r):
    finalize_nodes(p,r)
    store(f,p,r)

def finalize_nodes(p,r):
    from ten.polish import polish,finalize
    if p.get('edition') in (12,13):
        from twelve.details import supplement
        supplement(p,r['stats'])
        if p['edition']==13:
            from thirteen.contrasts import complete
            complete(p,r['stats'])
    elif p.get('edition') not in (14,15):polish(p,r)
    r['nodes']=build(p,r)
    if p.get('edition')==11:
        from eleven.editing import proofread
        proofread(r,p)
    if p.get('edition') in (12,13,14,15):
        from twelve.publication import qualify
        qualify(p,r)
    finalize(r,p)
    if p.get('edition') in (14,15):
        from fourteen.changes import locks
        locks(r)
        from fourteen.corrections import apply
        apply(p,r)
        if p["edition"]==15:
            from fifteen.review import settle
            settle(p,r)

def amend(f,p,revision,code,body):
    r=read(f,'output')
    check(revision==r['revision'],'已有新版本，请刷新后再改')
    n=next((a for a in r['nodes'] if a['code']==code),None)
    check(n and not n['proof'],'原始资料和复算项目不可直接覆盖')
    lines=[s.strip()for s in body.splitlines() if s.strip()]
    check(lines and len(body)<=16000 and lines!=n['body'],'正文为空、未修改或超长')
    ctx=p['name']+p['brief']+str([x for x in p['items'] if not n['ids'] or x['id'] in n['ids']])+str(r['research']['sources'])
    allowed=numbers(ctx+' '.join(n['body']))
    for s in sentences(body):
        why=reason(s,allowed) or unsupported(s,re.sub(r'\s+','',ctx))
        check(not why,why+'，请复核后再提交' if why else '')
    if p.get('edition') in (14,15):
        from fourteen.changes import log_edit
        log_edit(r,n,lines)
    n.update(body=lines,edited=True)
    r['revision']+=1
    store(f,p,r)
    return r['revision']
