"""Separate measurements from inferences and check the published claims across sections."""
import re
from collections import Counter,defaultdict
from atlas.claims import sentences
from fourteen.verification import crosscheck

def separate(text):
    return re.sub(r'(?<=[0-9%℃％米吨秒])，(?=(?:符合|满足|达到了?|超过了?|低于|高于)(?:《|GB|HJ|[ⅠⅡⅢⅣⅤ]|国家))','。',text)

def action(line):
    if re.search('应当|应在|宜在|建议|须|需对|需在|应将|核查|复测',line):return '措施'
    if re.search('《|GB[ /]|HJ[ /]|条例|规划要求',line):return '政策'
    if re.search('由于|表明|导致|因此|说明|可能|意味着|推断|引起|使得',line):return '解释'
    return '事实'

def bindings(line,rows):
    """Return only one unambiguous limit and its exact span in the sentence."""
    spans=defaultdict(list)
    for v in rows:
        endpoint=re.search(r'(?:到达|抵达|影响到)([^，。；]{2,16}?)(?:附近|水域|沿岸|，|。|；|$)',v.get('detail',''))
        if v['subject'] not in line and not (endpoint and endpoint[1] in line):continue
        h,m=divmod(v['minutes'],60)
        words={str(v['minutes'])+'分钟',v['value'].lstrip('><=≤≥ ')}
        if h:words.add(str(h)+'小时'+(str(m)+'分钟' if m else ''))
        for word in sorted(words):
            for match in re.finditer(r'(?<![\d.])'+re.escape(word)+r'(?!\d)',line):
                spans[match.span()].append(v)
    for (i,j),items in spans.items():
        if len({(v['sign'],v['k'],v['subject'])for v in items})!=1:continue
        if items[0]['sign']=='=':continue
        if re.search(r'(?:≥|≤|>|<|>=|<=|早于|晚于|至少|至多|超过|不少于|不大于|不小于)\s*$',line[:i]):continue
        if re.match('以上|以下',line[j:]):continue
        yield i,j,items[0]

def bound(line,rows):
    return next((v for i,j,v in bindings(line,rows)),None)

FUTURE=re.compile(r'(?:拟|计划|预计|预定).{0,30}(?:取消|撤销|迁建|搬迁|关闭|停用|关停)[，,](?:故|因此|将)?(?:无长期不利影响|无不利影响|不再受影响|可排除影响)')

def narrow(line,rows):
    evidence=[]
    if FUTURE.search(line):
        line=FUTURE.sub(lambda m:re.split('[,，](?=(?:故|因此|将)?(?:无|不再|可排除))',m[0])[0]+
                      '。该安排落实前，仍须按现状核实受影响范围和保护要求',line)
    if not re.search(r'不能|不可|不是|并非|不意味着|不等于|难以',line):
        line=re.sub(r'(?<![并不未难])(?:环境影响为零|不存在任何环境影响)','仍需区分直接施工影响和其他影响',line)
    for start,end,hit in reversed(list(bindings(line,rows))):
        prefix={'≥':'不早于','>=':'不早于','>':'晚于','≤':'不晚于','<=':'不晚于','<':'早于'}[hit['sign']]
        if re.search('持续|历时|长达|差值',line[max(0,start-6):start]):continue
        line=re.sub(r'(?<=时间)为$|(?<=时刻)为\Z','',line[:start])+prefix+line[start:]
        evidence.append(dict(k=hit['k'],rows=hit['rows'],cols=hit['columns']))
    return line,evidence

def problem(line,rows):
    if FUTURE.search(line):return '计划中的变更不能证明现状影响消失'
    if re.search('环境影响为零|不存在任何环境影响|完全消除.{0,6}环境影响',line):
        return '工程布置不能证明所有环境影响消失'
    if re.search('不应.{0,16}(?:响应对象|防护对象)|无需.{0,12}(?:响应|防护)',line):
        return '取消防护或响应须提供单独依据'
    if bound(line,rows):return '时间界限被写作确定值'
    return ''

def settle(p,r):
    from fifteen.conditions import restore
    restore(p,r)
    graph=r['analysis']
    by=defaultdict(list)
    for v in graph['decision']['times']:by[v['k']].append(v)
    for n in r['nodes']:
        if n['proof'] or n.get('edited') or n.get('container'):continue
        head=n['code'].split('.')
        key='.'.join(head[:2])
        pack=graph['mandates'][key]['pack'] if key in graph['mandates'] else r.get('summary15',{}).get(
            '0' if head[0]==str(len(p['outline'])+1) else head[0],[])
        if n['ids'] and not n.get('route') and (len(head)<3 or len(n['ids'])>1):
            text=''.join(n['body'])
            n['ids']=list(dict.fromkeys(n['ids']+[v['k'] for v in pack if v['subject'] in text]))
        times=[v for k in (n['ids'] or by) for v in by[k]]
        for i,paragraph in enumerate(n['body']):
            for line in sentences(paragraph):
                why=problem(line,times)
                if not why:continue
                revised,evidence=narrow(line,times)
                if line==revised or line not in n['body'][i]:continue
                n['body'][i]=n['body'][i].replace(line,revised)
                r['arbitrations'].append(dict(code=n['code'],line=line,result='限定结论',why=why,
                                               replacement=revised,evidence=evidence))

def audit(p,r):
    q=r['quality'];graph=r['analysis'];library=r['library15']
    listed={v.get('claim')for v in q['issues']}
    by=defaultdict(list);counts=Counter();conflicts=defaultdict(lambda:defaultdict(list))
    for v in graph['decision']['times']:by[v['k']].append(v)
    claims=r['lineage']['claims']
    q['conditions15']=r.get('conditions15',[])
    for record in q['conditions15']:
        originals=sentences(record['text'])
        for c in claims.values():
            if c['code']==record['code'] and c['line'] in originals and not c['locked']:
                c['sources']=[{k:record[k]for k in ('k','rows','cols')}]
                c['kind']='条件与决策原行'
    def flag(uid,reason):
        if uid in listed:return
        c=claims[uid]
        q['issues'].append(dict(claim=uid,code=c['code'],line=c['line'],reason=reason,match=c['kind']))
        listed.add(uid)
    for uid,c in claims.items():
        line=c['line']
        kind='计算' if c['kind']=='复算原句' or any(s.get('formula')for s in c['sources']) else action(line)
        c['role']=kind;counts[kind]+=1
        why=problem(line,[v for k in (c['ids'] or by)for v in by[k]])
        if why:flag(uid,why)
        if re.search('本期|本次|本工程',line):
            for name in graph['decision']['links']:
                if name not in line:continue
                if re.search('取消|不实施|不布置|不再设置|不安排',line):conflicts[name]['取消'].append(uid)
                elif re.search('本期新建|本次实施|本工程拟建|本期安排',line):conflicts[name]['实施'].append(uid)
    for name,status in conflicts.items():
        if len(status)<2:continue
        for items in status.values():
            for uid in items:flag(uid,name+'在不同段落有实施与取消两种表述，核对分项和时段')
    q['decision15']=dict(roles=counts,links=graph['decision']['links'],nodes=len(graph['decision']['nodes']),
            risks=Counter(m['risk'] for m in graph['mandates'].values()),cases=library['cases'],
            imported=len(library['learned']),experience=len(library['experience']))
    crosscheck(r)
