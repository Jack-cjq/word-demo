"""Commission one answer per decision, never pay a fixed word count per chapter."""
from atlas import inference as rt
from eleven.repair import paired,CONDITION,MECHANISM,VERIFY
from eleven.relations import pair
from ten.author import invoke,RULES,excerpt
from ten.catalog import TOPICS
from twelve.inputs import request_material
from twelve.review import review,scrub
from settings import check

def ask(f,key,prompt,fields,limit,stage):
    try:
        return invoke(f,key,prompt,fields,limit,stage)
    except ValueError as exc:
        if 'length' not in str(exc) and '专业复核字段不完整'not in str(exc):raise
        rt.log(f,stage='有界重写',code=key,reason=str(exc)[:100])
        return invoke(f,key,prompt+'\n上轮未完整结束。每个字段分别只写三个独立的短句，总长度减半。',fields,limit,stage)

def paragraphs(lines):
    parts=[]
    for s in lines:
        if parts and len(parts[-1])+len(s)<=225:parts[-1]+=s
        else:parts.append(s)
    return parts

def repair(f,code,parts,needs,sources,scope,ctx,r,seen):
    if not needs:return
    fields={f'item{chr(65+i)}':k for i,k in enumerate(needs)}
    probes=[]
    for name,k in fields.items():
        probes.append(name+'　'+needs[k]+'\n依据：'+sources[k]+'\n已保留：'+''.join(parts[k]))
    prompt='按指定缺口分别补写一段有新依据的分析，每项约100字。明确具体位置、工序或指标，避免数字与编号，不重复已有表述。'+RULES+'\n'+'\n'.join(probes)
    result=ask(f,code,prompt,list(fields),700+380*len(fields),'局部补写')
    changes={k:scrub(result[name],sources[k],scope[k],ctx,r['veto'],code,seen) for name,k in fields.items()}
    review(f,code,'\n'.join(dict.fromkeys(sources[k] for k in needs)),changes,r)
    for k,why in needs.items():
        body=''.join(changes[k])
        if body:parts[k].extend(changes[k])
        r['repairs'].append(dict(code=code,target=k,reason=why,ids=[x['id']for x in scope[k]],accepted=bool(body),body=body,cuts=[]))

def topic(f,p,g,r,idx,source,ctx,seen):
    code=g['code'];ids=g['ids'];job=r['analysis']['plan'][code];edge=job['edge']
    stats=r['stats'];cards=job['cards'];d=r['research']
    texts,joint,focus,policy=request_material(g,job,d,idx,source,stats)
    fields={'unit'+chr(65+i):k for i,k in enumerate(ids)}
    base='\n'.join(name+'\n'+texts[k] for name,k in fields.items())
    title=cards[0]['title']
    spec=TOPICS[g['topic']]['method']
    hints=' '.join(v['limit'] for v in cards)
    brief=f"""撰写《{p['name']}》{g['topic']}。{RULES}
方法：{spec}。同业分析角度：{focus}。约束：{hints} 政策限作方法依据：{policy}
主问题：{job['question']}
各unit分别写对应材料的分析，每项一段，直接写具体对象、时段和一组可核实的观察，再解释为何会改变工程判断。只选择一个代表性对象，简单资料从简，复杂资料约140字，严禁逐行复述全表。已有核算的直接分析成因假设及适用条件，勿抄核算。不得提及字段名、内部代号或引用其他项的数据。
synthesis 说明专题内最重要的差异和比较前提，约130字。effect 解释工序如何作用于具体受体，给出一种可能改变判断的情形，约180字。action 交代核实对象、先后次序、触发条件和结果不符时的处理，约120字。各段分工，不重复同一事实。
{base}"""
    current=p['edition'] in (13,14,15)
    if current:
        from thirteen.writing import commission
        from thirteen.audit import screen,omissions
        if p['edition']==15:
            from fifteen.author import commission as prepare15
            brief,base=prepare15(p,g,r,job,fields,texts,stats,focus,policy,spec)
        else:brief,base=commission(p,g,job,fields,texts,stats,focus,policy,spec,r['analysis']['types'])
        if p['edition'] in (14,15):
            request=job['commission']
            counter=request['counter']
            brief+='\n另行提出的核查问题（仅作线索，须以原始记录核实）：'+counter['risk']+counter['test']
            brief+='\n具体依据：'+'\n'.join(request['selected'])+'\n核查建议：'+'；'.join(request['experience'])
            brief+='\n仅用上述专题资料，核实比较方向、主客体和跨行汇总口径。区分规划值、实际值与条件假设。不要复述写作要求。'
    names=[*fields,'synthesis','effect','action']
    links=[]
    if edge:
        names.append('bridge')
        brief+=f"\nbridge 单独分析“{edge['object']}”在下面两条记录中不同的条件及其对实际选择的限制。必须写全对象名称及两端独有的证据，不臆测同一工况，不够关联时答不关联。约130字。\n{joint}"
        links=[dict(k=k,score=edge['score'],objects=[edge['object']],terms=[],ends=edge['ends'])for k in pair(edge) if k not in ids]
        if current:brief+='\n跨章联系只作假设。重点核实'+'、'.join(edge['path']+edge['cautions'])+'。'
    limit=1850+len(ids)*460
    if current:limit=2400+sum(v['chars']*2 for v in job['allocation'].values())
    if p['edition']==15:
        brief+='\n证据有限时只保留能成立的分析。禁止把题名、原表行号、年份当成观测值。'
    ans=ask(f,code,brief,names,limit,'专题研判')
    collective=[idx[k]for k in ids]
    scope={k:[idx[k]]for k in ids}
    sources=dict(texts)
    parts={}
    for name in names:
        k=fields.get(name,name)
        if k=='bridge':
            scope[k]=[idx[v]for v in pair(edge)]
            sources[k]=joint
        if k not in scope:
            scope[k]=collective
            sources[k]=base
        if p['edition']==15:
            from fifteen.review import separate
            ans[name]=separate(ans[name])
        parts[k]=scrub(ans[name],sources[k],scope[k],ctx,r['veto'],code,seen)
    secondary=''
    if job['deep']:
        second=cards[1] if len(cards)>1 else cards[0]
        secondary=second['title'] if len(cards)>1 else g['topic']+'的反向检验'
        prompts=''.join(idx[s['k']]['title']+'：'+s['text'] for s in job['signals'])
        previous=excerpt(parts['synthesis']+parts['effect']+parts['action'],430)
        query=f"""请以环评工程师身份直接提供《{p['name']}》的专业论证正文，专题为{secondary}。{RULES}
优先核查：{prompts}
原始依据：{base}
已有分析：{previous}
另选一组具体对象或工况，{second['ask']}
contrast 从一个具名对象和具体记录起笔，比较两种可能解释及其对判断的影响，约180字。
test 针对上面的另一种解释，指出能排除歧义的现场特征，判断改变后设计、施工或监测应作何调整，约150字。
两个字段均只写可直接入稿的完整中文段落，禁止输出任务解读或提纲。"""
        if current:
            query+='\n已有单项论点：'+excerpt([s for k in ids for s in parts[k]],1000)
            query+='\n优先选择尚未解释的另一地点、时段或反向分项，结合基准差异说明能推翻判断的具体情形。不能重复主论点。'
        if p['edition']==15:
            query+='\n只挑战可被具体记录证伪的判断，不要虚构第二种原因。对有界值保留比较符；不得假设安全条件已满足。'
        extra=ask(f,code,query,['contrast','test'],1500 if current else 1250,'独立深化')
        scope['challenge']=collective
        sources['challenge']=base+'\n'+prompts
        parts['challenge']=[s for field in ('contrast','test') for s in scrub(extra[field],sources['challenge'],collective,ctx,r['veto'],code,seen)]
    if current:screen(job,parts,stats,ids,r['veto'],code)
    if p['edition'] in (14,15):
        from fourteen.agents import rule_review
        rule_review(r,code,parts,ids)
    review(f,code,base+'\n'+joint+'\n'+policy,parts,r)
    needs={}
    for k in ids:
        if not parts[k] and not stats[k]:needs[k]='按具名对象复原观察，并说明此项的适用边界。'
    for k,task in [('synthesis','具体比较前提和主要差异'),('effect','工序和受体的作用机理'),('action','核验条件和处置顺序'),('challenge','能推翻原判断的替代解释和判别方法')]:
        if k in parts and not parts[k]:needs[k]=task
    if p['edition']!=15 and job['deep'] and len(''.join(parts['challenge']))<110:
        needs['challenge']='从具体对象和差异出发，检验另一种解释，并说明不同结果对应的工程调整。'
    if parts['effect'] and not MECHANISM.search(''.join(parts['effect'])) and not CONDITION.search(''.join(parts['effect'])):
        needs['effect']='说明这种差异怎样影响具体选择，在哪些条件下会改变。'
    if parts['action'] and not VERIFY.search(''.join(parts['action'])):needs['action']='具体如何验证假设及调整措施。'
    if current:
        needs.update(omissions(job,parts,ids,idx))
    # Recheck only altered claims. Never resend a whole chapter as a repair.
    for k in list(needs):
        if k not in ids:sources[k]=excerpt([v['text']for v in job['signals']],900)+'\n'+excerpt([s for a in ids for s in parts[a]],1100)+'\n'+g['title']
    if current:
        for i in range(0,len(needs),2):
            pending=list(needs)[i:i+2]
            repair(f,code,parts,{k:needs[k] for k in pending},sources,scope,ctx,r,seen)
        screen(job,parts,stats,ids,r['veto'],code)
        if p['edition'] in (14,15):rule_review(r,code,parts,ids)
    else:repair(f,code,parts,needs,sources,scope,ctx,r,seen)
    units={};calculated=[]
    for k in ids:
        lines=parts.pop(k)
        if not lines and stats[k]:
            units[k]=[v['text']for v in stats[k]]
            calculated.append(k)
        else:
            check(lines,'复核后单表缺失有效论据 '+idx[k]['title'])
            units[k]=paragraphs(lines)
    if parts.get('bridge') and not paired(''.join(parts['bridge']),edge,idx):
        r['veto'].append(dict(code=code,line=''.join(parts['bridge']),reason='两端未分别定位'))
        parts['bridge']=[]
    for k in ['synthesis','effect','action']+(['challenge'] if job['deep']else []):
        check(parts[k],f'{code} 补写未通过，缺少 {k} 论点')
    return dict(**g,units=units,calculated=calculated,question=title,review=job['question'],edge=edge,
                second=secondary,parts={k:paragraphs(v) for k,v in parts.items()},links=links,angles=[focus],cuts=[])
