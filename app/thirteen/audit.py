"""Detect omissions before repair and again in the published revision. Hits are review aids."""
import re
from eleven.repair import CONDITION,MECHANISM,VERIFY
from studio.rows import expanded_rows
from ten.checks import num

COMPARE=re.compile('高于|低于|相比|相较|之差|差异|相反|分别|变化|较大|较小|增加|减少|不同|对比|对照|一致|相比|上升|下降|由.+至|从.+至|大于|小于|相同|相近')
COUNTER=re.compile('相反|未必|若|即使|仍可能|可能|另一|反之|不能|也可能|并不|并非|不代表|不足以|未能|不宜|不一定|一旦|反而|不等于')
ACTION=re.compile('调整|控制|暂停|停止|限制|优化|避让|增设|加密|修正|减小|缩短|重新|补充|降低|布设|改变|加强|改用|改为|推迟|切换|隔离|修复|防护|纳入')
LINK=re.compile('导致|进而|影响|使得|改变|引起|传递|扩散|迁移|作用|传播|引发|制约|关系|增大|叠加|扰动|路径|意味着|造成|取决|通过|从而|决定|削弱')
TASKS={'对象比较':'明确两个可比对象的差异，条件不齐时指出不能比较的具体原因。',
       '作用机制':'结合工序、传播介质与具名对象说明影响形成的过程。',
       '反向验证':'检验与主判断相反的可能，并说明如何排除。',
       '核查与措施':'给出可观测的核查条件、触发后的具体处置和验证办法。',
       '适用边界':'交代外推到其他地点或时段受到哪些具体限制。'}

def findings(parts,deep,compare):
    text={k:''.join(v)for k,v in parts.items()}
    body=''.join(text.values())
    tests={'作用机制':LINK.search(text.get('effect','')),
           '核查与措施':VERIFY.search(text.get('action','')) and ACTION.search(text.get('action','')),
           '适用边界':CONDITION.search(body) or COUNTER.search(body)}
    if deep:tests['反向验证']=COUNTER.search(text.get('challenge',''))
    if compare:tests['对象比较']=COMPARE.search(body)
    return {key:bool(v) for key,v in tests.items()}

def omissions(job,parts,ids,idx):
    gaps={}
    for k in ids:
        if '对象差异' not in job['allocation'][k]['granted']:continue
        line=''.join(parts[k])
        rownames={v.strip()for row in expanded_rows(idx[k])[1:]for v in row[:1]
                  if 2<=len(v.strip())<=18 and not num(v) and v not in ('同左','合计','小计','平均')}
        if len(rownames)>=2 and not COMPARE.search(line) and sum(w in line for w in rownames)<2:
            gaps[k]=TASKS['对象比较']
    missing=findings(parts,job['deep'],any('对象差异' in s['targets'] for s in job['allocation'].values()))
    slots={'作用机制':'effect','核查与措施':'action','反向验证':'challenge','对象比较':'synthesis','适用边界':'effect'}
    for task,ok in missing.items():
        if not ok:gaps[slots[task]]=gaps.get(slots[task],'')+TASKS[task]
    return gaps

def screen(job,parts,stats,ids,log,code):
    methods={s['method'] for k in ids for s in stats[k]}
    for k,lines in parts.items():
        kept=[]
        for line in lines:
            why=''
            if '非等距年度变化率'in methods and re.search('呈.{0,4}线性|匀速增长|等速增长',line) and not re.search('不|未|难',line):
                why='相邻代表年增量不恒定，不能直接认定匀速变化'
            if '数量与规模反向变化'in methods and re.search('趋势一致|均同步减少|均呈下降|变化方向一致',line):
                why='分项存在反向变化，须限定范围和指标'
            if why:log.append(dict(code=code,line=line,reason=why))
            else:kept.append(line)
        parts[k]=kept

def assess_questions(p,r):
    q=r['quality']
    graph=r['analysis']
    q['semantics']=graph['types']
    for d in q['decisions']:
        code=d['code']
        job=graph['plan'][code]
        group=next(g for g in r['groups'] if g['code']==code)
        nodes=[n for n in r['nodes'] if (n['code']==code or n['code'].startswith(code+'.')) and not n['proof']]
        parts={}
        for n in nodes:
            key={group['question']:'effect','判断边界与核实要求':'action',group['second']:'challenge'}.get(n['title'],n['code'])
            parts[key]=n['body']
        checks=findings(parts,job['deep'],any('对象差异' in s['targets']for s in job['allocation'].values()))
        d.update(allocation=job['allocation'],checks=checks,edge=job['edge'])
        for key,ok in checks.items():
            if not ok:q['issues'].append(dict(code=code,reason='待查论证 · '+key,line=TASKS[key]+'建议查阅'+job['cards'][0]['request']+'。'))
