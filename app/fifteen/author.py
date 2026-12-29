"""Build assignments from decision questions. Anecdotes and example data never enter prompts."""
import re
from collections import defaultdict
from fifteen.logic import guidance
from fifteen.research import render,select
from ten.author import RULES,excerpt
from atlas.claims import sentences

BOUNDARY=('不同对象、情景和阶段必须分开。保留比较符号和空值含义。无本期工程只说明直接施工扰动的变化。'
          '到达时刻不是持续时间，不能据缺失或零值取消防护。解释须符合实测与计算的偏差方向。'
          '每段只写必要论据，不得重复已有论点、编造调查或推断计划已经实施。')

def challenge(f,p,g,r,source):
    from fourteen.agents import independent
    m=r['analysis']['mandates'][g['code']]
    if m['risk']=='关键':
        return independent(f,p,g,r,source)
    return dict(risk=m['counter'][0],test='对照'+m['conditions'][0]+'，只在口径一致时比较。')

def adjudicate(f,p,g,r,idx,source,ctx,seen,group):
    from fourteen.agents import adjudicate as judge
    m=r['analysis']['mandates'][g['code']]
    objections=[a for a in r['audits']if a['code']==g['code'] and a['status']=='待核']
    # A repeated review without stronger evidence belongs in the human queue.
    fresh=any(v['row'] not in r['analysis']['selection'].get(v['k'],[v['row']]) for v in m['pack'])
    if any(a['decision']=='冲突' for a in objections) or (m['risk']=='关键' and fresh and objections):
        return judge(f,p,g,r,idx,source,ctx,seen,group)
    for row in objections:
        r['arbitrations'].append(dict(code=g['code'],line=row['line'],result='待核',why='未取得新增依据，保留原审查意见。'+row['why'],evidence=[]))
    return group

def commission(p,g,r,job,fields,texts,stats,focus,policy,spec):
    plan=job['decision']
    own=defaultdict(list);extra=[]
    for v in plan['pack']:
        if v['k'] in g['ids']:own[v['k']].append(v['text'])
        else:extra.append(v['subject']+'：'+v['text'])
    sections=[]
    for field,k in fields.items():
        raw=texts[k].split('\n核算：')[0]
        hints=[s for s in own[k] if s not in raw]
        facts=sorted(stats[k],key=lambda a:0 if re.search('边界|约束|反向|变化|隔离',a['method']) else 1)
        calc=excerpt([x['text']for x in facts],min(1150,2600//len(fields)))
        texts[k]=raw+('\n同表补录：'+' '.join(hints) if hints else '')+('\n复算：'+calc if calc else '')
        demands=job['allocation'][k]['granted']
        sections.append(field+'（'+'、'.join(demands)+'）\n'+texts[k])
    base='\n'.join(sections)
    if extra:base+='\n跨表条件，仅用于综合判断，须先辨别同名异物：'+' '.join(extra)
    strategy=guidance(r['library15'],plan['route'])
    prompt=f"""撰写《{p['name']}》的{g['topic']}。{RULES}
核心决策：{job['question']}
{strategy}
方法：{spec}。反向核对：{job['cards'][0]['limit']}。其他专业经验：{focus}
{BOUNDARY}
简况：{p['brief'][:550]}。政策限于适用范围：{policy}
每个unit各写一段与本次决策直接相关的分析。列出能改变判断的对象、基准、量值和例外，说明原因证据和影响，不能用极值代替分布，也不照抄复算。单项只能使用同表数据。
synthesis 回答核心问题，指出控制条件或方案演变，写明权衡。effect 写出最有证据的一条影响路径，明确起点、中间过程和涉及对象，排除不成立的解释。action 仅针对前述风险提出可核验的行动、适用时段和反馈要求。分工写作，勿在各段重复提议复查。
{base}"""
    return prompt,base

def synthesis(p,r,ch,base,fields,policies):
    graph=r['analysis']
    codes={g['code']for g in p['plan']if not ch or g['chapter']==ch['number']}
    ordered=sorted((m for code,m in graph['mandates'].items()if code in codes),key=lambda m:-m['priority'])
    route=ordered[0]['route'] if ch else ('改扩建' if re.search('改扩建|扩建|改造',p['name']) else
                                      '建设取舍' if p['profile'] in ('channel','road','reservoir','port') else '现状比较')
    if ch:
        fields['lead']='直接指出本章控制因素、评价范围及其形成原因。'
        fields['judgment']='根据具体比较和例外得出本章判断，解释它如何改变后续方案或保护措施。避免重复分项结果。'
    else:
        fields['background']='写出本期建设任务的形成过程，把适用规划、已有条件、现实瓶颈和方案取舍连起来，引用准确文件全称。分自然段。'
        fields['issues']='从本期实际变更、影响路径和敏感对象引出评价重点。'
        fields['conclusion']='按关键取舍、调查基准、最不利影响、保护方案、风险与验收分别给出有条件的综合判断。交代哪些影响仍然存在，不复述背景。'
        fields['limits']='只写直接影响结论且尚未解决的具体条件。'
    subjects=defaultdict(set)
    for a in graph['decision']['nodes']:subjects[a['subject']].add(a['k'])
    allow={k for m in ordered for k in m['ids']}
    candidates=[a for a in graph['decision']['nodes'] if a['k'] in allow and
        (ch or ('变更' in a['tags'] or '约束'in a['tags']) and len(subjects[a['subject']])>1)]
    packet=select(candidates,690 if ch else 1200,subjects)
    if packet:
        base+='\n原始依据（标签仅用于定位，不写入正文）：\n'+'\n'.join(render(a)for a in packet)
    r.setdefault('summary15',{})[str(ch['number']) if ch else '0']=packet
    return base+'\n'+guidance(r['library15'],route)+BOUNDARY
