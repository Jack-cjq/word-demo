"""Browsable public examples, observed transitions and reviewed methods."""
from fifteen.logic import ROUTES,public,patterns
from fourteen.changes import library
from ten.run import fingerprint

def additions(db,scope,profile,index,references):
    docs=[]
    def put(key,title,agency,rows,**meta):
        if rows:
            stamp=fingerprint([title,rows,meta])
            docs.append(index(db,'v15-'+key,stamp,dict(name=title,agency=agency,**meta),rows))
    if scope=='reviews':
        rows=[(m['topic']+' · '+m['note'],m['body'],'',0,'experience')for m in library()
              if m['state']=='发布' and (not profile or profile==m['profile'])]
        put('accepted','已审核的经验','可用于新项目',rows)
        return docs
    if scope=='logic':
        put('routes','各类论证的写法','通用',[(k,v,'',0,'logic')for k,v in ROUTES.items()])
        for d in references():
            if d['role']=='guide' or profile and profile!=d['industry']:continue
            rows=[('相邻作用 · '+str(a['count'])+' 次',a['left']+' → '+a['right'],'',0,'transition')for a in patterns(d)]
            put('observed-'+d['id'],d['name'],'导入文献',rows,industry=d['industry'])
    for i,c in enumerate(public()):
        if profile and c['profile']!=profile:continue
        chain=' → '.join(c['steps'])
        text=chain if scope=='logic' else c['body']+'\n'+chain
        put(scope+str(i),c['name'],'公开案例',[(c['task']+' · '+c['name'],text,'',0,scope)],
            url=c['url'],industry=c['profile'],excerpt=True)
    return docs
