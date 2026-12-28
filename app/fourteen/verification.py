"""Reconcile objections against the published sentences after trimming and after each edit."""
from collections import defaultdict,Counter
from settings import check
import json
import re

def validate_run(f,run,p,r):
    from fourteen.runtime import TOOLS
    from ten.run import fingerprint
    from atlas.claims import sentences
    done=set()
    roles=Counter()
    failed=[]
    for t in map(json.loads,(f/'tasks.jsonl').read_text().splitlines()):
        check(t['start']>=run['started'] and t['input']==run['hash'],'任务执行时间或输入不属于本次运行')
        check(t['tool'] in TOOLS[t['role']] and set(t['deps'])<=done,'任务依赖或权限不符')
        if t['state']=='失败':failed.append(t['key'])
        if t['state']=='已执行':
            done.add(t['key'])
            roles[t['role']]+=1
    check('publish' in done and set(roles)==set(TOOLS),'未执行全部角色或尚未出稿')
    check(all('review'+g['code'] in done for g in p['plan']),'存在未经审查的专题')
    claims=r['lineage']['claims']
    expected={f"{n['code']}/{i}/{j}":line for n in r['nodes'] for i,s in enumerate(n['body']) for j,line in enumerate(sentences(s))}
    check(expected=={k:v['line']for k,v in claims.items()},'终稿逐句记录与正文不符')
    check(all(fingerprint(x['grid'])==r['lineage']['hashes'][x['id']] for x in p['items'] if x['kind']!='image'),'原表指纹不符')
    if r.get('publicationVersion'):
        from fourteen.proofs import derive
        checks={v['text']:v for v in derive(p)}
        for row in r['publication14']:
            check(checks.get(row['text'])=={k:v for k,v in row.items() if k!='code'},'终审核算记录无法复现')
            check(any(row['text']in n['body'] for n in r['nodes'] if n['code']==row['code']),'终审核算未入稿')
    # Match the live review desk even for reports saved before the last reconciliation change.
    crosscheck(r)
    q=r['quality']
    return dict(roles=roles,tasks=len(done),interruptions=failed,claims=len(claims),
                initial=Counter(v['decision'] for v in r['audits']),actions=Counter(a['result'] for a in r['arbitrations']),
                unresolved=len(q['pendingReview']),alerts=len(q['issues'])+len(q['pendingReview']),locks=q['locks'])

def crosscheck(r):
    from atlas.claims import sentences
    claims=r['lineage']['claims']
    q=r['quality']
    actual=defaultdict(list)
    for uid,c in claims.items():
        actual[c['line']].append(uid)
    final=[]
    records=defaultdict(list)
    for row in r['arbitrations']:
        records[row['line']].append(row)
        row['published']=actual[row['line']]
        row['revisedAt']=[uid for s in sentences(row.get('replacement','')) for uid in actual.get(s,[])]
    seen=set()
    for a in r['audits']:
        if a['status']=='保留' and a['decision']!='冲突':continue
        line=a['line']
        key=(a.get('origin',a['code']),line,a['why'])
        if key in seen:continue
        seen.add(key)
        matches=records[line]
        revisions=sorted({uid for v in matches for uid in v['revisedAt']})
        reason=a['why']
        if re.search('单位|年份|时段|工况|口径|基准|组别|范围',reason):kind='口径差异'
        elif re.search('条款|依据文件|政策|导则|标准',reason):kind='适用性'
        elif re.search('方向|反向|相反|数值|错误|计算|占比',reason):kind='数值与方向'
        elif re.search('矛盾|冲突|不符|不一致',reason):kind='来源冲突'
        elif re.search('未给|未列|缺|不足|依据|无法',reason):kind='证据不足'
        else:kind='解释待核'
        current=actual[line]
        state='原句待核' if current else '改写已入稿，含义待核' if revisions else '未逐字入稿'
        final.append(dict(origin=key[0],line=line,initial=a['decision'],why=reason,kind=kind,state=state,
                          published=current,revisedAt=revisions))
    q['disputes']=final
    q['pendingReview']=[]
    listed={v.get('claim') for v in q['issues']}
    for row in sorted(final,key=lambda v:v['initial']!='冲突'):
        for uid in row['published']+row['revisedAt']:
            if uid in listed:continue
            claim=claims[uid]
            q['pendingReview'].append(dict(claim=uid,code=claim['code'],line=claim['line'],match=claim['kind'],
                reason=row['initial']+'初判 · '+row['kind']+' · '+row['why']))
            listed.add(uid)
    for uid,c in claims.items():
        c['paragraph']=c['code']+'/'+str(c['index'])
        c['status']='待人工复核' if uid in listed else '未报警'
        c['version']=r['revision']
        note=q['manual'].get(uid)
        if note and note['signature']==c['signature']:c['status']=note['action']
    q['coverage']=[dict(code=code,targets=m['objectives'],checks=len(m['tests']),
                       risks=sum(v['origin']==code and bool(v['published']) for v in final))
                   for code,m in q['mandates'].items()]
