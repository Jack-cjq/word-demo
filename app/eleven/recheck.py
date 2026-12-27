"""Second independent GET for missing registry entries, retaining both audit outcomes."""
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor
from ten.research import selected,verify,exclusion,html
from studio.store import read,save

def check_again(f,p):
    info=read(f,'online')
    missing={a['url']:a for a in info['errors']}
    cards=[c for c in selected(p) if c[6] in missing and not exclusion(c[0],c[1],p['cutoff'])]
    if cards:
        with ThreadPoolExecutor(2) as pool:
            jobs=[(c,pool.submit(verify,c))for c in cards]
            for card,job in jobs:
                event=dict(previous=missing[card[6]],time=datetime.now(timezone.utc).isoformat())
                try:doc=job.result()
                except (OSError,ValueError,UnicodeError,html.etree.ParserError)as exc:
                    event['failure']=str(exc)[:180]
                else:
                    info['errors'].remove(missing[card[6]])
                    info['requests'].append(dict(name=card[3],url=card[6],retried=True))
                    info['sources'].append(doc)
                    event['verified']=doc['sha']
                info.setdefault('rechecks',[]).append(event)
        save(f,'online',info)
    return info

def reconcile(f,p,r):
    from ten.author import overview
    info=check_again(f,p)
    d=dict(r['research'])
    if {v['id']for v in info['sources']}=={v['id']for v in d['sources']}:return
    d['sources']=[{k:t for k,t in v.items() if k!='paragraphs'}for v in info['sources']]
    d['errors']=info['errors']
    r['research']=d
    r['overview']=overview(f,p,d,r['chapters'])
    save(f,'final-sources',d)
