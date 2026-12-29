"""Run within a fresh project directory. Only this run can own its checkpoints."""
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import re,time
from settings import check
from atlas import inference as rt
from studio.store import DEFAULT_MODEL,read,save
from ten.author import RULES,excerpt
from ten.review import finish
from ten.run import progress,fingerprint
from ten.research import scan
from ten.knowledge import retrieve
from eleven.recheck import check_again
from eleven.chains import describe,supports
from twelve.inputs import prepare,read_long
from twelve.review import review,scrub
from twelve.writer import ask,topic,repair,paragraphs

def knowledge(f,p):
    if (f/'research.json').is_file():return read(f,'research')
    info=scan(p)
    save(f,'online',info)
    info=check_again(f,p)
    check(info['sources'],'没有取得通过核验的政策页面')
    d=retrieve(f,p,info)
    save(f,'research',d)
    return d

def join(f,p,r,idx,ctx,seen):
    routes=r['analysis']['routes']
    for i in range(0,len(routes),3):
        progress(f,'跨章核对','核查多处证据与实施顺序',current=i+1,count=len(routes))
        section=routes[i:i+3]
        lines={f'case{n}':v for n,v in enumerate(section)}
        src={key:describe(v,idx) for key,v in lines.items()}
        base='\n'.join(k+' '+v['object']+'\n'+src[k] for k,v in lines.items())
        prompt=f"""为《{p['name']}》撰写综合评价。{RULES}
每项各讨论一个对象，写出全称与至少三处证据各自独有的具体特征，指出增加一项证据后原有判断如何变化，提出一项能排除歧义的核验要求。每项约180字，无可靠联系答不关联。禁止新增数字。不得把不同时期或不同地段误作同一观察。
{base}"""
        a=ask(f,'综合评价',prompt,list(lines),1850,'跨章综合')
        parts={k:scrub(a[k],src[k],[idx[z['k']]for z in v['ends']],ctx,r['veto'],'综合评价',seen) for k,v in lines.items()}
        review(f,'综合评价',base,parts,r)
        for k,v in lines.items():
            ok=supports(''.join(parts[k]),v,idx)
            r['chains'].append(dict(**v,body=paragraphs(parts[k])if ok else [],reasons=[] if ok else ['三端证据不足']))

def summarize(f,p,r,ctx,seen,ch=None):
    policies=r['research']['sources']
    if ch:
        key=str(ch['number'])
        groups=[g for g in r['groups']if g['chapter']==ch['number']]
        fields=dict(lead='以项目实际情况引出本章的核心矛盾，写约180字。',judgment='比较不同专题的作用条件，提出可操作的综合判断及其限制，写约260字。')
        base='\n'.join(g['title']+'。'+''.join(excerpt(g['parts'].get(k,[]),n) for k,n in [('synthesis',180),('effect',160),('action',120),('challenge',180),('bridge',120)])for g in groups)
        refs={s['key']for g in groups for s in r['research']['matches'][g['code']] if not s['book']}
        policies=[s for s in policies if s['id']in refs]
        label=ch['title']
    else:
        key=label='概述与结论'
        fields=dict(background='从国家政策、规划、区域约束引出建设任务与项目特征，注明有依据的文件全名，分四段约500字。',
          issues='说明主要评价问题与验证思路，约280字。',conclusion='从工程取舍、现状、影响、保护与风险逐项作有条件的综合判断，分五段约650字。',limits='提出实施前提和余留问题，约220字。')
        base='\n'.join(c['title']+excerpt(r['chapters'][str(c['number'])]['parts']['judgment'],300)for c in p['outline'])
    if p['edition'] in (13,14,15):
        if ch:
            fields['judgment']='结合分项差异和反例，说明哪个因素控制本章判断，逐项对应核实措施，分两三段约400字。'
            base+='\n'+excerpt([s['text']for g in groups for k in g['ids'] for s in r['stats'][k]],1350)
        else:
            fields['background']='按国家政策、区域环境约束、工程任务和方案取舍逐层展开，引用核验文件全名，分段约700字。'
            fields['conclusion']='逐项写明工程变化、主要受体、最不利情景、风险响应、措施与遗留问题，分段约1050字。'
    if p['edition'] in (14,15):
        from fourteen.consistency import summary_context
        base=summary_context(p,base)
    if p['edition']==15:
        from fifteen.author import synthesis
        base=synthesis(p,r,ch,base,fields,policies)
    material=p['name']+'\n'+p['brief']+'\n'+base+'\n'+'\n'.join('《'+s['name']+'》'+s['meaning']for s in policies)
    prompt='编写'+label+'。'+RULES+' 不重复下文，不扩大资料边界，不作政策符合性判定。只用下列事实，避免罗列数量。\n'+'\n'.join(k+' '+v for k,v in fields.items())+'\n'+material
    limit=(2100 if ch else 5200) if p['edition'] in (13,14,15) else (1650 if ch else 4100)
    a=ask(f,key,prompt,list(fields),limit,'综合研判')
    parts={k:scrub(a[k],material,[],ctx,r['veto'],key,seen)for k in fields}
    review(f,key,material,parts,r)
    needs={k:fields[k]for k in parts if not parts[k]}
    if needs:
        repair(f,key,parts,needs,{k:material for k in needs},{k:[]for k in needs},ctx,r,seen)
    check(all(parts.values()),'综合研判缺少必要论点 '+label)
    return dict(parts={k:paragraphs(s) for k,s in parts.items()},cuts=[])

def execute(f,p,first):
    if first:
        if p.get('edition') in (13,14,15):
            check(all(z.name in ('project.json','status.json','run.log') or z.name.isdigit()
                      for z in f.iterdir()),'新编制目录已有其他文件，请重新上传')
        check(not (f/'run.json').exists() and not any(f.glob('generation-*')) and not any(f.glob('audit-*'))
              and not any(f.glob('lead-*')) and not any((f/(k+'.json')).exists() for k in ('research','output','analysis','online','reviewed')),
              '须使用新项目，不能载入旧稿或缓存')
        save(f,'run',dict(hash=fingerprint(p),started=time.time(),version=p["edition"],project=f.name))
    run=read(f,'run')
    check(run['version']==p['edition'] and run['hash']==fingerprint(p) and run['project']==f.name,'项目或运行输入已变更')
    with rt.session(f,p),ThreadPoolExecutor(1)as pool:
        progress(f,'全表计算','核对原表、来源及跨章节联系',phase='running',done=0,total=1)
        future=pool.submit(knowledge,f,p)
        idx,stats,graph,source,spans,jobs=prepare(p)
        done=sum((f/(j['name']+'.json')).exists()for j in jobs)
        total=len(jobs)+len(p['plan'])+len(p['outline'])+4
        progress(f,'分析规划','按数据差异和受体关系分配论证任务',done=done,total=total)
        read_long(f,p,idx,stats,graph,source,spans,jobs)
        d=future.result()
        progress(f,'专题研判','核对模型显存预算与分时状态',1)
        rt.switch(f,DEFAULT_MODEL)
        r=dict(groups=[],chapters={},stats=stats,research=d,spans=spans,analysis=graph,
               edition=p["edition"],revision=1,veto=[],repairs=[],audits=[],chains=[])
        ctx=re.sub(r'\s+','',p['name']+p['brief']+str(p['items'])+str([s['name']for s in d['sources']]))
        seen=set()
        for i,g in enumerate(p['plan'],1):
            key=g['code']
            stage='专题研判与深化' if graph['plan'][key]['deep']else '专题研判'
            progress(f,stage,g['title'],current=i,count=len(p['plan']))
            r['groups'].append(topic(f,p,g,r,idx,source,ctx,seen))
            save(f,'topics',r['groups'])
            progress(f,'专题复核',g['title'],1)
        join(f,p,r,idx,ctx,seen)
        progress(f,'全文统稿','已核对跨章关系',1)
        for c in p['outline']:
            r['chapters'][str(c['number'])]=summarize(f,p,r,ctx,seen,c)
            progress(f,'全文统稿',c['title'],1)
        r['overview']=summarize(f,p,r,ctx,seen)
        progress(f,'核验与出稿','检查原表、结论与引用的对应关系',1)
        save(f,'reviewed',r)
        finish(f,p,r)
    progress(f,'审阅导出','技术审阅稿已生成',1,phase='ready',elapsed=round(time.time()-run['started'],2))
