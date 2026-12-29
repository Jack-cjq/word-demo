"""Bounded dependencies, project-private receipts and capability-scoped role execution."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import RLock
from time import time
import json,re,os
from atlas import inference as rt
from studio.store import read,save,DEFAULT_MODEL
from settings import check
from ten.run import progress,fingerprint
from ten.review import finalize_nodes,store
from twelve.inputs import prepare,read_long
from twelve.flow import join,summarize
from fourteen import agents,changes

TOOLS={'总工规划':('问题排序','依赖核查'),'资料取证':('长表取证',),'政策研究':('查验条款',),
       '计算分析':('全表复算',),'专业研判':('专题分析','跨章比对'),'反证审查':('先验核查','成文复核'),
       '裁决与修订':('定向查证','终稿裁决'),'编写与统稿':('章节统稿','概述与结论','核验出稿')}

# A role can work in several stages. Classify the actual tool invocation, including resumed attempts.
PHASES={'研究规划与核算':{'问题排序','全表复算'},'取证与政策核验':{'长表取证','查验条款'},
        '研判与反证':{'先验核查','专题分析','定向查证'},'跨章统稿':{'跨章比对','依赖核查','章节统稿','概述与结论'},
        '成文复核与出稿':{'成文复核','终稿裁决','核验出稿'}}

def receipts(f):
    tasks={}
    errors=[]
    for line in (f/'tasks.jsonl').read_text().splitlines():
        row=json.loads(line)
        if row['state']=='失败':errors.append(row)
        tasks[row['key']]=row
    run=read(f,'run')
    stages=[]
    for name,tools in PHASES.items():
        group=[v for v in tasks.values() if v['tool'] in tools]
        stages.append(dict(name=name,records=group,roles=list(dict.fromkeys(v['role'] for v in group))))
    return dict(stages=stages,failures=errors,gpuLayers=run['gpuLayers'],roles=list(TOOLS),
                fresh=not read(f,'project').get('branch'))

class Scheduler:
    def __init__(self,f,p,first):
        self.folder=f
        self.lock=RLock()
        self.done=set()
        self.events=[]
        if first:
            check(all(v.name in ('project.json','status.json','run.log') or v.name.isdigit() for v in f.iterdir()),
                  '须使用全新上传，不可加载已有生成或取证文件')
            layers=int(os.getenv('REPORT_GPU_LAYERS','54' if p['edition']==15 else '61'))
            check(0<=layers<=61,'GPU 层数应在 0 至 61 之间')
            from fifteen.logic import snapshot
            library=snapshot(p) if p['edition']==15 else {}
            save(f,'run',dict(hash=fingerprint(p),started=time(),version=p['edition'],project=f.name,gpuLayers=layers,
                              experience=library['experience'] if library else changes.accepted(p),library=library,
                              recipe='v15.1-'+fingerprint(library) if library else 'v14.2'))
        run=read(f,'run')
        check(run['hash']==fingerprint(p) and run['project']==f.name and run['version']==p['edition'] and p['edition'] in (14,15),'运行指纹不符，请重新上传')
        self.run=run
    def record(self,item):
        with self.lock:
            self.events.append(item)
            with (self.folder/'tasks.jsonl').open('a',encoding='utf8') as h:
                h.write(json.dumps(item,ensure_ascii=False)+'\n')
            save(self.folder,'activity',dict(recent=self.events[-12:],count=len(self.done),roles=list(TOOLS)))
    @contextmanager
    def task(self,key,role,tool,deps=()):
        check(tool in TOOLS[role] and all(k in self.done for k in deps) and key not in self.done,'任务权限或依赖有误 '+key)
        base=dict(key=key,role=role,tool=tool,deps=list(deps),start=time(),input=self.run['hash'])
        self.record(dict(**base,state='执行中'))
        try:yield
        except Exception as exc:
            self.record(dict(**base,state='失败',reason=str(exc)[:220]))
            raise
        with self.lock:
            self.done.add(key)
            self.record(dict(**base,state='已执行',seconds=round(time()-base['start'],3)))
    def call(self,key,role,tool,deps,fn,*args):
        with self.task(key,role,tool,deps):return fn(*args)

def execute(f,p,first):
    s=Scheduler(f,p,first)
    with rt.session(f,p),ThreadPoolExecutor(1) as pool:
        progress(f,'项目研究','核查版本、资料与适用范围',phase='running',done=0,total=1)
        future=pool.submit(s.call,'policy','政策研究','查验条款',(),agents.research,f,p)
        idx,stats,graph,source,spans,jobs=s.call('calc','计算分析','全表复算',(),prepare,p)
        with s.task('plan','总工规划','问题排序',['calc']):
            plan=graph['mandates']
            order=sorted(p['plan'],key=lambda g:-plan[g['code']]['priority'])
            save(f,'study',plan)
        n=len(order)
        done=sum((f/(j['name']+'.json')).exists()for j in jobs)
        total=len(jobs)+n*3+len(p['outline'])+4
        progress(f,'资料取证','按原表分批查证',done=done,total=total)
        s.call('read','资料取证','长表取证',['plan'],read_long,f,p,idx,stats,graph,source,spans,jobs)
        d=future.result()
        progress(f,'专业研判','核对分时推理状态',1)
        rt.switch(f,DEFAULT_MODEL)
        r=dict(groups=[],chapters={},stats=stats,research=d,spans=spans,analysis=graph,
               edition=p['edition'],revision=1,veto=[],repairs=[],audits=[],chains=[],arbitrations=[],controls=[])
        if p['edition']==15:
            from fifteen.author import challenge,adjudicate
            r['library15']=s.run['library']
        else:challenge,adjudicate=agents.independent,agents.adjudicate
        r['experience']=s.run.get('experience',[])
        r['recipe']=s.run.get('recipe')
        keep=changes.reuse(p,r)
        ctx=re.sub(r'\s+','',p['name']+p['brief']+str(p['items'])+str([a['name']for a in d['sources']]))
        seen=set()
        for i,g in enumerate(order,1):
            code=g['code']
            if code in keep:
                with s.task('review'+code,'总工规划','依赖核查',['read','policy']):
                    r['groups'].append(keep[code])
                    progress(f,'沿用未变专题',g['title'],3,current=i,count=n)
                continue
            progress(f,'先验反证',g['title'],current=i,count=n)
            m=plan[code]
            m['independent']=s.call('challenge'+code,'反证审查','先验核查',['read','policy'],challenge,f,p,g,r,source)
            progress(f,'专业研判',g['title'],1,current=i,count=n)
            group=s.call('topic'+code,'专业研判','专题分析',['challenge'+code],agents.analyze,f,p,g,r,idx,source,ctx,seen)
            progress(f,'争议复核',g['title'],1,current=i,count=n)
            s.call('review'+code,'裁决与修订','定向查证',['topic'+code],adjudicate,f,p,g,r,idx,source,ctx,seen,group)
            r['groups'].append(group)
            save(f,'topics',r['groups'])
            progress(f,'专题完成',g['title'],1)
        by={g['code']:g for g in r['groups']}
        r['groups']=[by[g['code']] for g in p['plan']]
        s.call('bridge','专业研判','跨章比对',['review'+g['code'] for g in order],join,f,p,r,idx,ctx,seen)
        with s.task('links','总工规划','依赖核查',['bridge']):
            r['controls']=[dict(object=v['object'],ends=v['ends'],accepted=bool(v['body']),
                                reasons=v['reasons']) for v in r['chains']]
            save(f,'analysis',graph)
        progress(f,'全文统稿','核对跨章联系',1)
        for ch in p['outline']:
            k=str(ch['number'])
            r['chapters'][k]=s.call('chapter'+k,'编写与统稿','章节统稿',['links'],summarize,f,p,r,ctx,seen,ch)
            progress(f,'全文统稿',ch['title'],1)
        r['overview']=s.call('summary','编写与统稿','概述与结论',['chapter'+k for k in r['chapters']],summarize,f,p,r,ctx,seen)
        progress(f,'成文复验','回查争议与修订依赖',1)
        with s.task('check','反证审查','成文复核',['summary']):
            review_result(r,p)
        with s.task('decision','裁决与修订','终稿裁决',['check']):
            save(f,'reviewed',r)
            finalize_nodes(p,r)
        s.call('publish','编写与统稿','核验出稿',['decision'],store,f,p,r)
    progress(f,'审阅导出','技术审阅稿已生成',1,phase='ready',elapsed=round(time()-s.run['started'],2))

def review_result(r,p):
    from atlas.claims import sentences
    for code,value in [*r['chapters'].items(),('概述与结论',r['overview'])]:
        scope=[k for g in r['groups'] if code=='概述与结论' or str(g['chapter'])==code for k in g['ids']]
        for target,paragraphs in value['parts'].items():
            revised=[]
            for para in paragraphs:
                parts={target:sentences(para)}
                agents.rule_review(r,code,parts,scope)
                if parts[target]:revised.append(''.join(parts[target]))
            check(revised,code+' 出稿复核后须重新核实 '+target)
            value['parts'][target]=revised
