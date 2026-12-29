"""Read-only verification of V12–V15 projects. No model, retrieval or network calls."""
from collections import Counter,defaultdict
from argparse import ArgumentParser
import json,re
from settings import check
from studio.store import read
from ten.planning import ROOT
from ten.run import fingerprint
from twelve.inputs import prepare
from twelve.publication import redundant
from twelve.details import supplement

def breakdown(events):
    sums=defaultdict(Counter)
    for e in events:
        if 'out' not in e:continue
        s=sums[e['stage']]
        s.update(calls=1,seconds=e['seconds'],input=e['tokens'],output=e['out'])
        for part in ('load','prefill','decode'):
            if part+'_ns' in e:s[part]+=e[part+'_ns']/1e9
    return {k:{a:round(b,3)for a,b in v.items()}for k,v in sums.items()}

def verify(p,r):
    idx,stats,graph,source,spans,jobs=prepare(p)
    if p.get('edition') not in (14,15):supplement(p,stats)
    if p.get('edition') in (13,14,15):
        from thirteen.contrasts import complete
        if p.get('edition') not in (14,15):complete(p,stats)
        check(graph['types']==r['analysis']['types'],'列语义变化，请复核输入')
        check(graph['plan']==r['analysis']['plan'],'研究问题和预算有变化')
        check(graph['routes']==r['analysis']['routes'],'跨章凭据有变化')
    check(stats==r['stats'],'计算结果与按当前算法重算的结果不符')
    check(spans==r['spans'],'全行覆盖与编制时不一致')
    check(graph['work']==r['analysis']['work'],'编制时的任务分配与当前计划不同')
    nodes={n['code']:n for n in r['nodes']}
    check(len(nodes)==len(r['nodes']),'章节编码重复')
    check(Counter(k for n in nodes.values()for k in n['assets'])==Counter(idx.keys()),'资料未唯一落入正文')
    check(all(n['body'] or n.get('container') for n in nodes.values()),'存在空白章节')
    proof=defaultdict(list)
    for n in nodes.values():
        if n['proof']:
            for k in n['ids']:proof[k].extend(n['body'])
    printed=0
    for k,items in stats.items():
        grid=idx[k]['grid']
        text=''.join(proof[k])
        repeats=redundant(items)
        for fact in items:
            if fact['text'] in text:printed+=1
            else:check(fact['text']in repeats,'未在对应核算段找到计算结果 '+k)
            check(all(1<=i<=len(grid) for i in fact['rows']) and
                  all(1<=j<=len(grid[0]) for j in fact['columns']),'核算越界 '+k)
    row_refs=0
    for c in r['citations']:
        check(0<=c['index']<len(nodes[c['code']]['body']),'引用段落越界')
        for k,label,row in zip(c['keys'],c['labels'],c['rows'],strict=True):
            check(r['labels'][k]==label and 0<=row<=len(idx[k]['grid']),'引用标签或行号错误')
            row_refs+=bool(row)
    q=r['quality']
    return dict(**graph['work'],facts=sum(map(len,stats.values())),printed=printed,rowRefs=row_refs,
                deepPublished=sum(d['deep'] and d['completed']for d in q['decisions']),
                audits=Counter(v['status'] for v in q['audits']),
                pending=Counter(v['reason']for v in q['issues'] if v['reason']in
                    ('需跨行或查文件复核','数值或符号未对应，请核实','跨节重复')),
                repairs=len(q['repairs']),retained=sum(bool(v['retained'])for v in q['repairs']),
                partial=sum(bool(v.get('partial'))for v in q['repairs']),
                cross=len(q['links']),three=q['chains'])

def measure(f,*,word=False):
    run=read(f,'run')
    p=read(f,'project')
    status=read(f,'status')
    check(status['phase']=='ready' and status['done']==status['total'],'尚未完成全卷')
    check(run['version']==p['edition'] and run['version'] in (12,13,14,15) and run['project']==f.name and run['hash']==fingerprint(p),'非本项目或输入已变更')
    report=read(f,'output')
    events=[json.loads(line) for line in (f/'timing.jsonl').read_text().splitlines()]
    check(all(e['time']>=run['started']for e in events),'存在早于本次启动的计时记录')
    result=dict(profile=p['profile'],revision=report['revision'],elapsed=status['elapsed'],
                wallStart=run['started'],work=verify(p,report),requests=breakdown(events))
    if p['edition'] in (14,15):
        from fourteen.verification import validate_run
        result['agents']=validate_run(f,run,p,report)
    if p['edition']==15:
        from fifteen.validation import verify as replay15
        result['decision']=replay15(run,p,report)
    if word:
        from studio.render import document
        from thirteen.verify import inspect_export
        result['docx']=inspect_export(f,p,report,document(f,p,report))
    return result

if __name__=='__main__':
    parser=ArgumentParser(description='按原始行重算并检查十二至十五版已完成的报告，输出首稿计时及当前修订指标')
    parser.add_argument('project',nargs='+',help='项目编号，可传入多个编号')
    parser.add_argument('--word',action='store_true',help='另在内存中导出 Word 并对照原表、图件和图表数据')
    args=parser.parse_args()
    for key in args.project:
        check(re.fullmatch('[0-9a-f]{32}',key),'请输入项目编号')
    print(json.dumps([measure(ROOT/key,word=args.word) for key in args.project],ensure_ascii=False,indent=2))
