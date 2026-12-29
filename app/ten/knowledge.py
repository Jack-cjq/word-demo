"""Rank only compatible reference works and checked official pages, isolated by project."""
import re
from collections import Counter
from atlas.library8 import catalogue,connection
from atlas.retrieval import Engine,fuse,learn
from ten.catalog import TOPICS,PROFILES
from studio.store import save
from ten.planning import detect

def eligible(p):
    own=re.split(r'工程|项目|环境影响|建设',p['name'])[0]
    result={}
    if p.get('edition') in (11,12,13,14,15):
        from eleven.shelf import references
        books=references()
    else:books=catalogue()
    for book in books:
        name=book['name']
        other=re.split(r'工程|项目|环境影响|环评|建设',name)[0]
        if own and own in name or p['name'] in name or len(other)>=4 and other in p['name']:continue
        with connection() as db:
            first=''.join(t[0] for t in db.execute('SELECT body FROM blocks WHERE book=? ORDER BY seq LIMIT 15',(book['id'],)))
        if p['name'] in first or len(own)>=4 and own in first:continue
        labels=detect(dict(name=name,brief='',items=[]))
        if book.get('industry',labels[0]['key'] if labels else '') in (p['profile'],*p['related']):result[book['id']]=name
    return result

def grams(text):
    return set(w[i:i+2]for w in re.findall('[一-龥]{2,}',text)for i in range(len(w)-1))

def retrieve(f,p,info):
    import numpy as np
    books=eligible(p)
    rows=[]
    with connection() as db:
        for k,name in books.items():
            for r in db.execute('SELECT seq,section,body FROM blocks WHERE book=? ORDER BY seq',(k,)):
                if len(r['body'])>=28 and '· 表格' not in r['section'] and p['name']not in r['body']:
                    rows.append((k,name,r['seq'],r['section']+' '+r['body']))
    for v in info['sources']:
        for j,body in enumerate([v['meaning']]+v['paragraphs']):
            if len(body)>=16:rows.append((v['id'],v['name'],j,v['name']+' '+body))
    texts=[r[3]for r in rows]
    items={x['id']:x for x in p['items']}
    queries=[g['topic']+' '+TOPICS[g['topic']]['method']+' '+' '.join(items[k]['title'] for k in g['ids'])for g in p['plan']]
    save(f,'index',dict(books=books,paragraphs=len(rows),state='编码适用文献'))
    encoder=Engine('embedding')
    vectors=encoder.run(texts)
    sims=encoder.run(['为这个句子生成表示以用于检索相关文章：'+q for q in queries])@vectors.T
    words=[grams(s) for s in texts]
    pairs=[];orders=[]
    for q,sim in zip(queries,sims):
        keys=grams(q)
        sparse=sorted(range(len(rows)),key=lambda i:-len(keys&words[i])/(10+len(words[i]))**.5)
        order=fuse(sparse[:30],list(map(int,np.argsort(-sim)[:30])))[:6]
        pairs.extend((q,texts[i])for i in order);orders.append(order)
    scores=iter(Engine('rank').run(pairs))
    result={}
    for g,order in zip(p['plan'],orders):
        entries=[]
        for i in order:
            key,name,seq,t=rows[i];score=float(next(scores))
            if not grams(g['topic']+TOPICS[g['topic']]['method'])&words[i]:continue
            entries.append(dict(key=key,name=name,paragraph=seq,score=round(score,3),angles=learn(t),book=key in books))
        result[g['code']]=sorted(entries,key=lambda e:-e['score'])[:3]
    save(f,'index',dict(books=books,paragraphs=len(rows),state='已重排',queries=len(queries)))
    return dict(matches=result,sources=[{k:a for k,a in v.items()if k!='paragraphs'}for v in info['sources']],
        errors=info['errors'],cutoff=info['cutoff'])
