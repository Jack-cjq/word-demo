"""Local search surfaces are separate from the generation index. Nothing here is sent to a model."""
import json,re,threading
from studio.store import read
from studio.rows import expanded_rows
from ten.planning import ROOT,detect,PROFILES
from atlas import library8
from settings import check

_lock=threading.Lock()
SIZE=18

def schema(db):
    db.execute("CREATE TABLE IF NOT EXISTS roles12 (book TEXT PRIMARY KEY, role TEXT)")
    db.execute('CREATE TABLE IF NOT EXISTS tags11 (book TEXT PRIMARY KEY, industry TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS sources11 (id TEXT PRIMARY KEY, stamp TEXT, meta TEXT)')
    db.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS search11 USING fts5(
        book UNINDEXED,seq UNINDEXED,section,body,k UNINDEXED,position UNINDEXED,kind UNINDEXED,tokenize='trigram')""")

def tag(book,industry,role=None):
    check(role in (None,'example','guide','case'),'文献用途不正确')
    check(industry in PROFILES,'请选择文献的行业')
    with library8.connection() as db:
        schema(db)
        check(db.execute('SELECT id FROM books WHERE id=?',(book,)).fetchone(),'没有这份文献')
        if role:db.execute('INSERT OR REPLACE INTO roles12 VALUES (?,?)',(book,role))
        db.execute('INSERT OR REPLACE INTO tags11 VALUES (?,?)',(book,industry))

def references():
    with library8.connection() as db:
        schema(db)
        roles=dict(db.execute('SELECT book,role FROM roles12'))
        tags=dict(db.execute('SELECT book,industry FROM tags11'))
    books=library8.catalogue()
    for b in books:
        b['role']=roles.get(b['id'],'example')
        matches=detect(dict(name=b['name'],brief='',items=[]))
        b['industry']=tags.get(b['id'],matches[0]['key'] if matches else 'general')
    return books

def project_rows(f,p):
    yield '项目说明',p['name']+'　'+p['brief'],'',0,'brief'
    ocr=read(f,'ocr') if (f/'ocr.json').exists() else {}
    for x in p['items']:
        k=x['id']
        if x['kind']=='image':
            yield x['title'],ocr.get(k) or x['title'],k,0,'image'
        else:
            for i,row in enumerate(expanded_rows(x),1):
                yield x['title'],' ｜ '.join(row),k,i,x['kind']
    if (f/'output.json').exists():
        for n in read(f,'output')['nodes']:
            for j,para in enumerate(n['body'],1):
                yield n['code']+'　'+n['title'],para,n['code'],j,'report'

def index(db,key,stamp,meta,rows):
    old=db.execute('SELECT stamp,meta FROM sources11 WHERE id=?',(key,)).fetchone()
    if old and old[0]==stamp:return json.loads(old[1])
    db.execute('DELETE FROM search11 WHERE book=?',(key,))
    values=[(key,i,*row) for i,row in enumerate(rows,1)]
    db.executemany('INSERT INTO search11 VALUES (?,?,?,?,?,?,?)',values)
    meta.update(id=key,parts=len(values))
    db.execute('INSERT OR REPLACE INTO sources11 VALUES (?,?,?)',(key,stamp,json.dumps(meta,ensure_ascii=False)))
    return meta

def sync(db,scope,profile,project):
    from fifteen.catalog import additions
    if scope in ('logic','examples'):return additions(db,scope,profile,index,references)
    if scope=='methods':
        from twelve.planner import CARDS
        import hashlib
        items=[(label,prompt+' '+guard,'',0,'method') for pattern,label,prompt,guard in CARDS]
        from thirteen.methods import METHODS
        items.extend((label,ask+' '+limit+' 建议查阅'+request,'',0,'method')
                     for scope,domain,label,ask,limit,request in METHODS if not profile or scope in ('通用',profile))
        stamp=hashlib.sha256(str(items).encode()).hexdigest()
        return [index(db,'methods12',stamp,dict(name='分析方法与审查要点',agency='专业方法'),items)]
    if scope=='books':
        return [b for b in references() if not profile or profile==b['industry']]
    items={}
    for path in sorted(ROOT.glob('*/project.json'),key=lambda a:-a.stat().st_mtime):
        f=path.parent
        if project and project!=f.name:continue
        p=read(f,'project')
        if p.get('edition') not in (11,12,13,14,15) or (profile and profile not in [p['profile'],*p['related']]):continue
        if scope=='reviews':
            if not (f/'output.json').exists():continue
            out=read(f,'output')
            records=[(a['code']+'　'+a['reason'],a['line'],'',0,'review')for a in out['veto']]
            key='review-'+f.name
            meta=dict(name=p['name'],industry=p['profile'],project=f.name,edition=p['edition'])
            stamp=str((f/'output.json').stat().st_mtime_ns)
            if records:items[key]=index(db,key,stamp,meta,records)
        elif scope=='projects':
            sources=[f/s for s in ('project.json','ocr.json','output.json')]
            stamp='ed'+str(p['edition'])+','.join(str(v.stat().st_mtime_ns) if v.exists() else '-' for v in sources)
            meta=dict(name=p['name'],industry=p['profile'],edition=p['edition'])
            items[f.name]=index(db,f.name,stamp,meta,project_rows(f,p))
        elif (f/'online.json').exists():
            for src in read(f,'online')['sources']:
                key=src['sha']
                if key not in items:
                    rows=((src['number'] or src['agency'],text,'',j,'policy')for j,text in enumerate(src['paragraphs'],1))
                    doc=index(db,key,key,dict(name=src['name'],url=src['url'],date=src['date'],agency=src['agency']),rows)
                    items[key]=dict(doc,projects=[])
                items[key]['projects'].append(p['name'])
    if scope=='reviews' and not project:return additions(db,scope,profile,index,references)+list(items.values())
    return list(items.values())

def browse(q):
    scope=q.get('scope','projects')
    profile=q.get('industry','');project=q.get('project','')
    check(scope in ('projects','books','policy','methods','reviews','logic','examples') and (not profile or profile in PROFILES),'检索范围错误')
    query=q.get('q','').strip();terms=list(dict.fromkeys(query.split()))
    check(len(query)<=120 and len(terms)<=10,'请使用 120 字以内、最多 10 个词检索')
    dbtable='blocks' if scope=='books' else 'search11'
    pos=max(int(q.get('start',0)),0)
    with _lock,library8.connection() as db:
        schema(db)
        docs=sync(db,scope,profile,project)
        if scope=='books' and q.get('kind'):docs=[d for d in docs if d['role']==q['kind']]
        if scope=='policy' and q.get('kind'):
            docs=[d for d in docs if bool(re.search('导则|规范|标准',d['name']))==(q['kind']=='tech')]
        where=[];values=[]
        long=[t for t in terms if len(t)>=3]
        if long:
            where.append(dbtable+' MATCH ?')
            values.append(' AND '.join('"'+t.replace('"','""')+'"' for t in long))
        for t in terms:
            if len(t)<3:
                where.append('(instr(body,?) OR instr(section,?))');values.extend([t,t])
        kind=q.get('kind','')
        if scope=='projects' and kind in ('report','raw'):
            where.append("kind='report'" if kind=='report' else "kind!='report'")
        condition=' AND '.join(where) or '1'
        counts=dict(db.execute(f'SELECT book,count(*) FROM {dbtable} WHERE {condition} GROUP BY book',values))
        for d in docs:d['hits']=counts.get(d['id'],0)
        key=q.get('doc','')
        if not any(d['id']==key for d in docs):
            key=next((d['id'] for d in docs if d['hits']),docs[0]['id'] if docs else '')
        total=counts.get(key,0)
        pos=min((max(0,total-1)//SIZE)*SIZE,pos)
        cols='seq,section,body'+(',k,position,kind' if scope!='books' else '')
        blocks=db.execute(f'SELECT {cols} FROM {dbtable} WHERE {condition} AND book=? ORDER BY seq LIMIT ? OFFSET ?',values+[key,SIZE,pos])
        result=[dict(a)for a in blocks]
        return dict(docs=docs,doc=key,total=total,start=pos,size=SIZE,rows=result)
