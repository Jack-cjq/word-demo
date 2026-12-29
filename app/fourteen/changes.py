"""Immutable project branches, bounded review actions and explicit human locks."""
from uuid import uuid4
from datetime import datetime,timezone
from copy import deepcopy
from shutil import copyfile
import re
from settings import check
from studio.store import read,save
from ten.run import fingerprint
from ten.planning import ROOT,configure
from atlas.claims import sentences

def now():
    return datetime.now(timezone.utc).isoformat()

def affected(plan,keys):
    keys=set(keys)
    return [code for code,g in plan.items() if keys.intersection(g['ids']+g['depends'])]

def fork(f,p,form):
    r=read(f,'output')
    check(p['edition'] in (14,15) and r['revision']==form['revision'],'请刷新后再创建修订')
    item=next(v for v in p['items'] if v['id']==form['k'] and v['kind']=='table')
    row=int(form['row'])
    col=int(form['col'])
    check(1<row<=len(item['grid']) and 1<=col<=len(item['grid'][0]),'请选择原表数据行和列')
    check(not any(a<=col<=c and b<=row<=d and (col,row)!=(a,b) for a,b,c,d in item['merges']),'请修改合并区域首格')
    val=form['value'].strip()
    old=item['grid'][row-1][col-1]
    check(val!=old and len(val)<=512 and not re.search(r'[\x00-\x1f]|^=',val),'值未变化、过长或含控制字符或公式')
    item['grid'][row-1][col-1]=val
    before=p['plan']
    configure(p,p['choice'],p['moves'])
    check(p['plan']==before,'此次更改影响目录，请通过重新上传核对章节')
    root=ROOT/uuid4().hex
    p.update(id=root.name,branch=dict(parent=f.name,revision=r['revision'],change=dict(k=item['id'],row=row,col=col,
        old=old,value=val),affected=affected(r['analysis']['mandates'],[item['id']]),parentHash=fingerprint(r)))
    root.mkdir()
    for a in p['items']:
        if a['kind']=='image':copyfile(f/a['id'],root/a['id'])
    save(root,'project',p)
    save(root,'status',dict(phase='draft',stage='修订核对',done=0,total=0,message='请确认变更范围和政策日期'))
    return root.name

def parent(p):
    ref=p['branch']
    check(re.fullmatch('[0-9a-f]{32}',ref['parent']),'修订来源无效')
    old=read(ROOT/ref['parent'],'report-'+str(int(ref['revision'])))
    check(fingerprint(old)==ref['parentHash'],'来源稿已变更，请核实版本')
    return old

def reuse(p,r):
    if 'branch' not in p:return {}
    old=parent(p)
    check([(g['code'],g['ids'],g['title']) for g in old['groups']]==[(g['code'],g['ids'],g['title']) for g in p['plan']],
          '目录已改变，请独立新建项目')
    new=r['analysis']['mandates']
    invalid=set(affected(new,[p['branch']['change']['k']]))|set(p['branch']['affected'])
    keep={}
    prior=old['research']
    sources=lambda data:{s['id']:s['sha'] for s in data['sources']}
    changed=(sources(prior)!=sources(r['research']) or prior['cutoff']!=r['research']['cutoff'] or
             old.get('experience',[])!=r.get('experience',[]) or old.get('recipe')!=r.get('recipe'))
    for g in old['groups']:
        key=g['code']
        if changed or key in invalid or prior['matches'][key]!=r['research']['matches'][key]:continue
        if old['analysis']['plan'][key]!=r['analysis']['plan'][key]:continue
        keep[key]=g
        new[key]['independent']=old['analysis']['mandates'][key]['independent']
        for a in old['audits']:
            if a.get('origin',a['code'])==key:r['audits'].append(dict(a,code=key))
    r['carry']=[dict(code=n['code'],title=n['title'],body=n['body']) for n in old['nodes'] if n.get('edited')]
    r['history']=[dict(time=now(),action='原表修订',change=p['branch']['change'],retained=list(keep),
                       affected=[key for key in new if key not in keep])]
    return keep

def locks(r):
    for before in r.pop('carry',[]):
        n=next((a for a in r['nodes'] if a['code']==before['code'] and a['title']==before['title']),None)
        check(n and not n['proof'],'人工锁定段落位置改变，请手动合并 '+before['code'])
        if n['body']!=before['body']:
            r.setdefault('revisit',[]).append(dict(code=n['code'],reason='原表变更，人工锁定正文需复核',proposal=n['body']))
        n.update(body=before['body'],edited=True)

def log_edit(r,n,lines,action='人工修订'):
    deps=set(n['ids'])
    codes=affected(r['analysis']['mandates'],deps)
    r.setdefault('history',[]).append(dict(time=now(),action=action,code=n['code'],before=n['body'],after=lines,affected=codes))
    related=[v for v in r['nodes'] if v['level']==1 or (deps.intersection(v['ids']) and not v['proof'])]
    r['revisit']=[a for a in r.get('revisit',[]) if a['code']!=n['code']]
    marked={a['code'] for a in r['revisit']}
    for v in related:
        if v!=n and v['code'] not in marked:r['revisit'].append(dict(code=v['code'],reason='关联段落已修改，请核实判断与摘要'))
    r['manual']={k:v for k,v in r.get('manual',{}).items() if v['code'] not in {n['code'],*(a['code'] for a in related)}}

def decide(f,p,form):
    from ten.review import store,amend
    from fourteen.evidence import Evidence
    r=read(f,'output')
    check(r['revision']==form['revision'],'修订号已变化，请刷新')
    uid=form['claim']
    item=r['lineage']['claims'][uid]
    n=next(a for a in r['nodes'] if a['code']==item['code'])
    action=form['action']
    if action=='采纳':
        check(not n.get('edited') and not n['proof'],'人工锁定或复算段落须单独编辑')
        choice=next(a for a in r['arbitrations'] if a['line']==item['line'] and a.get('suggestion')
                    and a['result']=='待核' and a['code']==form['origin'])
        lines=n['body'].copy()
        i=item['index']
        lines[i]=lines[i].replace(item['line'],choice['suggestion'],1)
        return amend(f,p,r['revision'],n['code'],'\n'.join(lines))
    check(action in ('保留并说明','退回补证','重新定位'),'未知复核动作')
    note=form['note'].strip()
    check(len(note)<=500 and (note or action=='重新定位'),'请填写复核理由或需要补充的资料')
    if action=='重新定位':
        label,refs=Evidence(p,r['stats'],r['research']['sources']).locate(item['line'],[])
        note='全项目回查 · '+label
    else:refs=item['sources']
    record=dict(time=now(),code=n['code'],claim=uid,action=action,note=note,sources=refs,signature=item['signature'])
    r.setdefault('manual',{})[uid]=record
    r.setdefault('history',[]).append(record)
    r['revision']+=1
    store(f,p,r)
    return r['revision']

def library():
    return read(ROOT,'methods14') if (ROOT/'methods14.json').is_file() else []

def propose(f,p,form):
    from ten.catalog import TOPICS
    check(form['topic'] in TOPICS,'请选择适用专题')
    r=read(f,'output')
    check(any(v['topic']==form['topic'] for v in p['plan']),'专题不属于本项目')
    method=form['body'].strip()
    check(10<=len(method)<=160 and not re.search(r'\d|https?://|[<>]|[{}\[\]]',method) and p['name'] not in method,
          '请提炼为不带项目名称、数值、网址或标记的通用核查方法，10 至 160 字')
    rows=library()
    check(not any(m['body']==method and m['state']!='撤销' for m in rows),'该建议已提交')
    rows.append(dict(id=uuid4().hex,profile=p['profile'],topic=form['topic'],body=method,state='候选',
                     project=f.name,revision=r['revision'],time=now()))
    save(ROOT,'methods14',rows)

def moderate(form):
    rows=library()
    row=next(v for v in rows if v['id']==form['id'])
    check((row['state'],form['action']) in [('候选','发布'),('候选','撤销'),('发布','撤销')],'状态已变更')
    note=form['note'].strip()
    check(4<=len(note)<=160,'请填写去标识及适用性复核记录或撤销理由')
    row.update(state=form['action'],note=note,reviewed=now())
    save(ROOT,'methods14',rows)

def accepted(p):
    return [dict(id=v['id'],topic=v['topic'],body=v['body']) for v in library()
            if v['state']=='发布' and v['profile']==p['profile'] and any(g['topic']==v['topic'] for g in p['plan'])]
