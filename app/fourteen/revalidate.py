"""Apply the current CPU publication checks to an existing V14 run. Preview by default."""
import argparse,re
from studio.store import LOCK,read
from ten.planning import ROOT
from ten.review import store
from ten.run import fingerprint
from settings import check
from fourteen.corrections import apply
from fourteen.changes import now

def revalidate(folder,revision,write=False):
    from twelve.benchmark import verify
    from tempfile import TemporaryDirectory
    from pathlib import Path
    with LOCK:
        r=read(folder,'output')
        p=read(folder,'project')
        check(read(folder,'status')['phase']=='ready' and p['edition']==14,'仅适用于已完成的十四版项目')
        check(fingerprint(p)==read(folder,'run')['hash'],'输入指纹已变化')
        check(r['revision']==revision,'版本变化，请重新确认')
        check(not r.get('manual') and r.get('publicationVersion')!='v14.7','已执行终审或已有人工复核记录')
        old=len(r['arbitrations'])
        existing=len(r.get('publication14',[]))
        apply(p,r)
        changes=r['arbitrations'][old:]
        if not changes and len(r['publication14'])==existing:return dict(state='无实质改动',revision=revision)
        r['revision']+=1
        r.setdefault('history',[]).append(dict(time=now(),action='终审复算',
            affected=sorted({v['code'] for v in changes+r['publication14']}),note='按原始行列复核并重新检查关联正文'))
        verify(p,r)
        with TemporaryDirectory()as tmp:store(Path(tmp),p,r)
        if write:
            check(read(folder,'output')['revision']==revision and not (folder/f'report-{revision+1}.json').exists(),'提交前修订号变化')
            store(folder,p,r)
        return dict(state='保存' if write else '预演',actions=len(changes),proofs=len(r['publication14']),revision=r['revision'])

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('project')
    ap.add_argument('revision',type=int)
    ap.add_argument('--write',action='store_true')
    args=ap.parse_args()
    check(re.fullmatch('[a-f0-9]{32}',args.project),'项目编号无效')
    print(revalidate(ROOT/args.project,args.revision,args.write))
