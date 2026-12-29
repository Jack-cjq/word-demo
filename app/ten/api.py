"""Environment report platform. Reports are immutable revisions, imports create separate projects."""
import re,json,time,sys,subprocess,traceback,zipfile
from datetime import date
from pathlib import Path
from collections import Counter
from urllib.parse import urlsplit,parse_qs,quote
from settings import check
from studio.uploads import files
from studio.store import read,save,LOCK
from studio.intake import collect
from studio.render import document
from ten.catalog import PROFILES,TOPICS,CHAPTERS
from ten.planning import ROOT,create,configure

def status(f):
    s=read(f,'status')
    if (f/'activity.json').is_file():s['activity']=read(f,'activity')
    if s['phase']=='running' and time.time()-s['heartbeat']>900:s.update(phase='error',message='编制进程超过15分钟未响应，请检查运行日志并续跑')
    if (f/'run.json').is_file():s['started']=read(f,'run')['started']
    if (f/'index.json').is_file():s['index']=read(f,'index')
    return s

def sample_path(k):
    check(k in PROFILES,'未知样例')
    if k in ('road','industry','solar'):
        return Path(__file__).resolve().parents[1]/'examples'/(k+'.zip')
    return ROOT.parent/'demo.zip' if k=='channel' else ROOT/'samples'/(k+'.zip')

def summary(f):
    p=read(f,'project')
    return dict(id=f.name,edition=p['edition'],name=p['name'],industry=p['industry'],profile=p['profile'],time=(f/'project.json').stat().st_mtime,
        count=dict(Counter(x['kind']for x in p['items'])),sections=len(p['outline'])+2,topics=len(p['plan']),status=status(f))

def detail(f,p):
    s=status(f)
    tiny=[dict({k:v for k,v in x.items() if k not in ('grid','merges')},rows=len(x.get('grid',[]))) for x in p['items']]
    result=dict(**{**p,'items':tiny},status=s,comparison=(f/'comparison.html').is_file())
    if (f/'online.json').exists():
        a=read(f,'online')
        for src in a['sources']:src.pop('paragraphs')
        result['online']=a
    if (f/'research.json').exists():result['matches']=read(f,'research')['matches']
    if p.get('edition') in (14,15):
        if (f/'study.json').is_file():result['study']=read(f,'study')
        elif not p['pending'] and p['plan']:
            from twelve.inputs import prepare
            result['study']=prepare(p)[2]['mandates']
    if s['phase']=='ready':
        r=read(f,'output')
        if p.get('edition') in (14,15):
            from fourteen.verification import crosscheck
            crosscheck(r)
            result['study']=r['analysis']['mandates']
            if p['edition']==15:
                from fifteen.validation import compare,unit_cells
                r['quality']['units15']=compare(unit_cells(p,r['analysis']['types']),r['lineage']['claims'])
            if (f/'tasks.jsonl').is_file():
                from fourteen.runtime import receipts
                result['receipts']=receipts(f)
        result.update(revision=r['revision'],nodes=r['nodes'],quality=r['quality'],veto=r['veto'],stats=r['stats'],
            questions=[dict(code=g['code'],question=g['review'],links=g['links'])for g in r['groups']])
    return result

def launch(f,p,day):
    s=status(f)
    check(s['phase']in ('draft','error'),'请勿重复启动')
    check(not p['pending'] and not p['confirm'] and p['plan'],'请先核对工程类型和未分配的资料')
    check(not any(status(path.parent)['phase']=='running' for path in ROOT.glob('*/status.json') if path.parent!=f),'本机有项目正在编制，请稍后重试')
    first=not (f/'run.json').exists()
    if first:
        check(re.fullmatch(r'20\d\d-\d\d-\d\d',day) and date.fromisoformat(day)<=date.today(),'请输入有效的政策截止日期')
        p['cutoff']=day
        save(f,'project',p)
    save(f,'status',dict(phase='running',message='正在启动',stage='编制准备',done=0,total=0,heartbeat=time.time()))
    try:
        with (f/'run.log').open('ab') as log:
            subprocess.Popen([sys.executable,'-m','ten.run',f.name,'first'if first else 'resume'],stdout=log,stderr=log)
    except OSError:
        save(f,'status',s)
        raise

def append(f,p,parts):
    from tempfile import TemporaryDirectory
    with TemporaryDirectory()as tmp:
        items,sources=collect(Path(tmp),parts,append=True)
        check(not set(sources)&set(p['sources']),'资料重名，请更名后再上传')
        check(len(items)+len(p['items'])<=600,'资料超过600项')
        for x in items:
            old=x['id']
            x['id']=str(len(p['items'])+1)
            if x['kind']=='image':(f/x['id']).write_bytes((Path(tmp)/old).read_bytes())
            p['items'].append(x)
        p['sources']+=sources
        configure(p,p['choice'],p['moves'])
        save(f,'project',p)

def route(h,data):
    u=urlsplit(h.path)
    op,*args=u.path.removeprefix('/ten/').split('/')
    q={k:v[0]for k,v in parse_qs(u.query).items()}
    if op=='home' and data is None:
        projects=[summary(a.parent)for a in ROOT.glob('*/project.json') if (a.parent/'status.json').is_file()]
        return h.send(dict(projects=sorted([x for x in projects if x["edition"] in (11,12,13,14,15)],key=lambda x:-x['time']),profiles=PROFILES,topics=TOPICS,chapters=CHAPTERS,
             agents=True,samples=[k for k in PROFILES if sample_path(k).is_file()],today=date.today().isoformat()))
    if op=='shelf' and data is None:
        from eleven.shelf import browse as shelf
        return h.send(shelf(q))
    if op=='experience':
        from fourteen.changes import moderate,library
        with LOCK:
            if data:moderate(json.loads(data))
            return h.send(dict(rows=library()))
    if op=='tag' and data:
        from eleven.shelf import tag
        form=json.loads(data)
        tag(form['id'],form['industry'],form.get('role'))
        return h.send(dict(saved=True))
    if op=='sample' and data is None:
        file=sample_path(args[0].removesuffix('.zip'))
        check(file.is_file(),'尚无该资料包')
        return h.send(file.read_bytes(),'application/zip')
    if op=='upload' and data:
        f=create(files(h,data),edition=15)
        return h.send(dict(id=f.name))
    check(args and re.fullmatch('[0-9a-f]{32}',args[0]),'工程标识有误')
    f=ROOT/args[0]
    check((f/'project.json').is_file(),'未找到工程')
    if data is None:
        if op=='status':return h.send(status(f))
        p=read(f,'project')
        if op=='view':return h.send(detail(f,p))
        if op=='difference':
            from fourteen.consistency import compare_rows
            check(p['edition'] in (14,15),'用于十四版和十五版项目')
            return h.send(compare_rows(p,q))
        if op=='claims':
            check(p['edition'] in (14,15) and status(f)['phase']=='ready','尚无可查证的正文')
            r=read(f,'output')
            check(r['revision']==int(q['revision']),'请刷新稿件')
            return h.send({k:v for k,v in r['lineage']['claims'].items() if v['code']==q['code']})
        if op in ('item','image'):
            x=next(x for x in p['items'] if x['id']==args[1])
            if op=='image':
                check(x['kind']=='image','该资料不是图片')
                return h.send((f/x['id']).read_bytes(),x['mime'])
            if (f/'ocr.json').exists():x['ocr']=read(f,'ocr').get(x['id'],'')
            return h.send(x)
        if op=='compare':
            check((f/'comparison.html').is_file(),'该项目还没有对照文档')
            return h.send((f/'comparison.html').read_bytes(),'text/html')
        if op=='word':
            check(status(f)['phase']=='ready','报告尚未完成')
            rev=int(args[1].removesuffix('.docx'))
            check((f/f'report-{rev}.json').exists(),'版本不存在')
            raw=document(f,p,read(f,f'report-{rev}'))
            h.send_response(200)
            h.send_header('Content-Type','application/vnd.openxmlformats-officedocument.wordprocessingml.document')
            h.send_header('Content-Length',str(len(raw)))
            h.send_header('Content-Disposition',"attachment; filename*=UTF-8''"+quote(p['name']+'-技术审阅稿-R'+str(rev)+'.docx',safe=''))
            h.end_headers()
            return h.wfile.write(raw)
    else:
        with LOCK:
            p=read(f,'project')
            s=status(f)
            form=json.loads(data) if op!='append' else {}
            if op=='start':launch(f,p,form.get('cutoff',''))
            elif op in ('fork','decide','propose'):
                from fourteen.changes import fork,decide,propose
                check(p['edition'] in (14,15) and s['phase']=='ready','当前版本不支持该操作')
                if op=='fork':return h.send(dict(id=fork(f,p,form)))
                if op=='decide':return h.send(dict(revision=decide(f,p,form)))
                propose(f,p,form)
            elif op=='edit':
                from ten.review import amend
                check(s['phase']=='ready','稿件尚未就绪')
                amend(f,p,form['revision'],form['code'],form['body'])
            elif op in ('configure','append'):
                check('branch' not in p,'局部修订不可重排目录，请另建项目')
                check(s['phase']=='draft','编制后资料已锁定，请新建项目')
                if op=='append':append(f,p,files(h,data))
                else:
                    if p['edition'] in (14,15) and 'scope' in form:
                        from fourteen.agents import scope
                        scope(p,form['scope'])
                    configure(p,form['choice'],form['moves'])
                    save(f,'project',p)
            else:raise ValueError('未知操作')
        return h.send(dict(id=f.name))
    raise ValueError('请求方式或地址不正确')

def handle(h,data=None):
    try:return route(h,data)
    except (ValueError,TypeError,KeyError,StopIteration,IndexError,zipfile.BadZipFile) as exc:
        return h.send(dict(error=str(exc)or'输入文件或资料编号不正确'),status=400)
    except (ConnectionResetError,BrokenPipeError):raise
    except Exception:
        traceback.print_exc()
        return h.send(dict(error='处理失败，请检查容器日志'),status=500)
