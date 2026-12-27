"""Commission only missing claims after veto. Re-review new work against its own evidence."""
from collections import defaultdict
import re
from atlas.claims import sentences,amounts
from ten.author import invoke,screen,RULES,excerpt
from ten.arbitration import unsupported,examine
from ten.evidence import sample
from ten.alignment import coordinate_claim
from ten.polish import SUPPRESS,direct_read
from ten.knowledge import grams
from ten.run import progress,fingerprint
from studio.store import save
from eleven.relations import pair,evidence,clean
from ten.checks import num

CONDITION=re.compile('若|一旦|前提|取决|仅在|仍需|当.+时|方可|不等同|不能|区别|不可|不代表|并非|不宜|不足以|受制于|依据|须|应以|需结合|需核|需按|需对|限制|方能|不意味着|受.+影响')
MECHANISM=re.compile('影响|决定|可能|反映|意味着|说明|表明|导致|制约|增加|下降|取决|取代|替代|差异|区分|相反|差距|高于|低于|有关|相关|易使|传递|相比|覆盖|分别对应')
VERIFY=re.compile('核实|验证|核对|核查|复核|复测|对照|监测|检查|核验|记录|观测|校验|测量|比对|确认|检测|跟踪|追踪|校核|核算|核定|对比')
ABSOLUTE=re.compile(r'不会(?:影响|产生|造成|对)|不存在.{0,4}风险|无不利影响|实际已|必然|已落实|完全避免|无影响|^不关联|^无需补写|^无须补写|^无法补写|^不能补写|^无须关联')
def forbidden(s):
    if ABSOLUTE.search(s):return '未限定的结论或无效补写'
    return next((v for exp,v in SUPPRESS if re.search(exp,s)),'')
def same(a,b):
    if a==b:return True
    aa,bb=grams(a),grams(b)
    return len(aa)>12 and len(aa&bb)/len(aa|bb)>.72

def gaps(g,k,idx,lost,stats):
    x=idx[k];current=''.join(g['units'][k])
    if any('隔离' in i['method'] for i in stats):return ''
    if any(i['method'] in ('分级行列对应','按受体分列到达时刻')for i in direct_read(x)):return ''
    if not current:return '原分析已被剔除。严禁写任何数字、倍率、单位转换或内部编号。采用表中具名对象与具体字段重建观察、用途与适用边界'
    dense=any(not re.search('序号|编号|名称|型号|代码|年份|类别|时间|日期|联系方式|经度|纬度',h) and
              sum(num(row[j]) for row in x['grid'][1:])>=3 for j,h in enumerate(x['grid'][0]))
    if dense and not amounts(current) and not stats:
        return '缺少量化依据。只选择同一行中有明确对象、单位和字段的实值，解释其约束'
    if lost and not CONDITION.search(current):return '删句后适用条件缺失。解释保留判断的限制及独立验证方法'
    if not (CONDITION.search(current) or MECHANISM.search(current)):
        return '只有描述。写出指标或措施全称，说明该项记录对方案比选、监测布点或实际管理有哪些具体限制。'
    if lost and not MECHANISM.search(current):return '删句后缺少推理。用独立原始记录说明差异怎样影响判断'
    return ''

def check_scale(x):
    suspect=re.compile(r'(?<!\d)10[1-9]\s*(?:m[23³²]|N/|粒|个|尾|株|吨|kg|mg|cells|ind/)')
    columns=[j for j,v in enumerate(x['grid'][0],1) if suspect.search(v)]
    if not columns:return []
    names='、'.join('“'+clean(x['grid'][0][j-1])+'”' for j in columns)
    return [dict(text=f'表头{names}的连续数字可能含有未保留的上标。核对原件中的计量单位及倍率前，不宜换算或与其他量纲的记录合并。',method='表头倍率待核',rows=[1],columns=columns)]

def prepare(r,idx):
    lost=defaultdict(list)
    for v in r['veto']:
        if v.get('unit'):lost[v['unit']].append(v['reason'])
    for g in r['groups']:
        code=g['code'];part=g['parts']
        for key,body in [*g['units'].items(),*part.items()]:
            keep=[]
            for para in body:
                lines=[]
                for s in sentences(para):
                    why=forbidden(s)
                    if why:
                        r['veto'].append(dict(code=code,reason=why,line=s))
                        lost[key].append(why)
                    else:lines.append(s)
                if lines:keep.append(''.join(lines))
            body[:]=keep
        for k in g['ids']:
            facts=r['stats'][k]
            facts.extend(check_scale(idx[k]))
            bad=next((v for v in facts if '隔离' in v['method']),None)
            if bad:
                r['veto'].append(dict(code=code,reason=bad['method'],line=''.join(g['units'][k])))
                g['units'][k]=[bad['text']]
                continue
            why=gaps(g,k,idx,lost[k],facts)
            if why:
                yield g,k,why,idx[k]['title']+'\n'+sample(idx[k],1900),[k]
        edge=g.get('edge')
        if edge and part.get('bridge'):
            text=''.join(part['bridge'])
            if not paired(text,edge,idx):
                r['veto'].append(dict(code=code,reason='跨章两端均须有独立依据',line=text))
                part['bridge']=[]
                yield g,'bridge','跨章判断缺一端依据。明确写出“'+edge['object']+'”，将两个来源各自特有的条件联系到判断，若无关答“不关联”',evidence(edge,idx),list(pair(edge))
        methods=[('effect',MECHANISM,'论证缺少传递路径或可比较条件，结合具体活动说明另一种可能解释'),
                 ('action',VERIFY,'缺少区分不同解释的核验步骤。指出具体核查对象及可能改变判断的结果')]
        for field,pattern,msg in methods:
            if not pattern.search(''.join(part[field])):
                base='\n'.join(idx[k]['title']+'：'+sample(idx[k],1500//len(g['ids']))for k in g['ids'])
                yield g,field,msg,base,g['ids']

def paired(text,edge,idx):
    if edge['object'] not in clean(text):return False
    a,b=[grams(evidence(dict(ends=[z],object=edge['object']),idx))for z in edge['ends']]
    t=grams(text)
    return bool(t&(a-b) and t&(b-a))

def target(g,key):
    return g['units'][key] if key in g['units'] else g['parts'][key]

def verify(answer,job,idx,seen,avoid):
    g,key,why,base,ids=job
    from eleven.sequence import clocks,DURATION
    has_clock=any(clocks(idx[k]) for k in ids)
    cuts=[];accepted=[]
    for para in screen(answer,base,cuts):
        for s in sentences(para):
            msg=unsupported(s,clean(base)) or forbidden(s)
            if has_clock and DURATION.search(s):msg='记录时刻不能确定启停持续时间'
            if not msg and key in idx:msg=coordinate_claim(s,idx[key])
            if not msg and (s in seen or any(same(s,b) for b in avoid)):msg='未增加独立依据'
            if msg:cuts.append(dict(text=s,reason=msg))
            else:accepted.append(s)
    return accepted,cuts

def accept(text,job,idx):
    g,key,why,base,ids=job
    if not text:return False
    if key=='bridge':return paired(text,g['edge'],idx)
    if key=='action':return bool(VERIFY.search(text))
    if key=='effect':return bool(MECHANISM.search(text))
    if why.startswith('缺少量化'):return bool(amounts(text) and (CONDITION.search(text) or MECHANISM.search(text)))
    if why.startswith('删句后适用'):return bool(CONDITION.search(text))
    return bool(CONDITION.search(text) or MECHANISM.search(text))

def request_batch(f,prompt,fields,work):
    """Split an overlong response at item boundaries. Keep each item's evidence intact."""
    from atlas.inference import log
    note='\n\n'.join(work)
    header=prompt.removesuffix(note)
    if len(fields)>1 and (f/('split-'+fingerprint(prompt)+'.json')).is_file():
        return split_batch(f,header,fields,work)
    try:
        return invoke(f,'审后补写',prompt,fields,2100,'审后补写')
    except ValueError as exc:
        if '复核结果不完整' not in str(exc) or "'length'" not in str(exc):raise
        log(f,stage='补写超限退回',items=len(fields),reason=str(exc))
        if len(fields)==1:
            return invoke(f,'审后补写',prompt+'\n只回答两个短句，限120字。',fields,900,'审后补写')
        save(f,'split-'+fingerprint(prompt),dict(items=len(fields),reason=str(exc)))
        return split_batch(f,header,fields,work)

def split_batch(f,header,fields,work):
    mid=len(fields)//2
    result={}
    for span in (slice(None,mid),slice(mid,None)):
        prompt=header+'\n\n'.join(work[span])
        result.update(request_batch(f,prompt,fields[span],work[span]))
    return result

def refill(f,p,r,idx):
    jobs=list(prepare(r,idx))
    seen={s for g in r['groups']for paras in [*g['units'].values(),*g['parts'].values()]for s in sentences(''.join(paras))}
    log=[];r['repairs']=log
    for start in range(0,len(jobs),4):
        batch=jobs[start:start+4]
        progress(f,'审后补写','回查原始记录并复审',current=start+1,count=len(jobs))
        fields=[];work=[];contexts=[]
        for n,(g,key,why,base,ids) in enumerate(batch):
            current=excerpt(target(g,key),300)
            fields.append('item'+str(n))
            work.append(f"item{n}｜{g['title']}。{why}。现有论点勿重复：{current}\n仅可使用下列材料：\n{base}")
            contexts.append(f"item{n}｜{base}")
        prompt=f"""为《{p['name']}》修复独立技术审查后缺失的论点。{RULES}
各项严格独立，分别写一段有新依据的专业分析，按对象、观察、推断前提、可检验条件展开。只回答所缺问题。不得混用不同来源、补造原因或推定等级。用具体工序或指标作主语，不用“此字段”“该记录”“验证方法为”等提示用语。不描述审查、误差修订、缺项或生成过程。没有独立有效论据就回答“无需补写”。每项不超过180字。\n"""+'\n\n'.join(work)
        result=request_batch(f,prompt,fields,work)
        proposals=[];flat=[]
        for field,job in zip(fields,batch):
            g,key,why,base,ids=job
            avoid=sentences(''.join(target(g,key)+g['parts']['synthesis']))
            accepted,cuts=verify(result[field],job,idx,seen,avoid)
            proposals.append((len(flat),accepted,cuts))
            flat+=accepted
        audit=examine(f,dict(ids=[],source='\n'.join(contexts)),idx,flat) if flat else {}
        for job,(offset,lines,cuts) in zip(batch,proposals):
            g,key,why,base,ids=job
            keep=[]
            for i,s in enumerate(lines,offset+1):
                if str(i) in audit or s in seen:
                    cuts.append(dict(text=s,reason=audit.get(str(i),'重复')))
                else:keep.append(s)
            text=''.join(keep)
            passed=accept(text,job,idx)
            if passed:
                target(g,key).append(text)
                seen.update(keep)
            log.append(dict(code=g['code'],target=key,ids=ids,reason=why,accepted=passed,body=text if passed else '',cuts=cuts))
        save(f,'repairs',log)
    for g in r['groups']:
        for k in g['ids']:
            if g['units'][k]:continue
            if r['stats'][k] or direct_read(idx[k]):
                facts=r['stats'][k] or direct_read(idx[k])
                g['units'][k]=[v['text'] for v in facts]
                g.setdefault('calculated',[]).append(k)
                r['veto'].append(dict(code=g['code'],reason='仅保留原表复算，推论待核',line=idx[k]['title']))
                continue
            raise ValueError(f"{g['code']} {idx[k]['title']} 经复审仍无有效论据，须核查原件")
