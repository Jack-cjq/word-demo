"""Publish missing, co-located prerequisites. A shared name alone is never a decision link."""
from collections import defaultdict
import re
from studio.rows import expanded_rows
from settings import check

RISK=re.compile('安全隐患|无法满足|不能满足|不具备|能力不足|不足以|无法保证|超过限值|不满足要求|制约因素')
CHOICE=re.compile('暂缓|不实施|不得|不予|不具备.{0,8}条件|不再设置|停止使用|完成前|方可|改为')
EXCLUDE=re.compile(r'^[，。；、]|[（(]\d+[）)]|详见|参见|附图|表\d|(?:消除|解决|避免).{0,12}(?:隐患|问题)|采取措施后|[{}<>]|输入|输出|指令|https?://')

def paired(rows):
    """Pair a recorded hazard and a constrained choice from adjacent columns, never different rows."""
    groups=defaultdict(list)
    for v in rows:
        text=v['text']
        if '关联' in v['tags'] or not 10<=len(text)<=140 or EXCLUDE.search(text):continue
        if not text.endswith('。') or re.search('^(?:但|此|另|同时|该|其|由于上述)',text):continue
        groups[v['k'],v['row'],v['subject']].append(v)
    for (k,row,name),group in groups.items():
        risks=[a for a in group if '约束' in a['tags'] and RISK.search(a['text'])]
        actions=[a for a in group if '变更' in a['tags'] and CHOICE.search(a['text'])]
        if len(risks)!=1 or len(actions)!=1:continue
        a,b=risks[0],actions[0]
        if b['col']!=a['col']+1 or a['text']==b['text']:continue
        yield k,row,name,a,b

LENGTH=re.compile(r'(?<![\d.])\d+(?:\.\d+)?(?:km|m|公里|米)(?![³²\d])')
def directions(k,grid):
    for i,row in enumerate(grid[1:],2):
        for j,x in enumerate(row):
            if j==0 or len(row[j-1])<4 or len(row[j-1])>36:continue
            if not any('点位' in h or '断面' in h for h in grid[0]):continue
            for left,right in (('上游','下游'),('下游','上游')):
                if x.count(left)<2 or right in x:continue
                lengths=set(LENGTH.findall(x))
                if len(lengths)<2:continue
                yield dict(k=k,rows=[i],cols=[j,j+1],subject=row[j-1],word=left,other=right,lengths=lengths)

def check_locations(n,records,r):
    from atlas.claims import sentences
    for index,para in enumerate(n['body']):
        for line in sentences(para):
            updated=line;refs=[]
            if '证据链完整' in line and '排除其他' in line:
                updated=re.sub('证据链完整，排除其他','仍需对照同期背景与现场记录，排查其他',line)
            if re.search('监测点位|监测断面|布点|监测以',line) and not re.search('建议|待核|应设置|拟增设',line):
                match=[v for v in records if v['other']in line and
                       len(set(LENGTH.findall(line))&v['lengths'])>=2 and
                       (set(LENGTH.findall(line))<=v['lengths'] or v['subject'] in line)]
                if len(match)==1:
                    hit=match[0]
                    revised=hit['subject']+'的点位说明重复列出“'+hit['word']+'”，'+hit['other']+'断面的位置和距离须对照布点图确认。'
                    suffix=re.search('，(监测项目为.+|频率为.+)$',line)
                    if suffix:revised+=suffix[1]
                    refs=[{k:hit[k]for k in ('k','rows','cols')}]
                    updated=revised
            if updated!=line and line in n['body'][index]:
                n['body'][index]=n['body'][index].replace(line,updated)
                r['arbitrations'].append(dict(code=n['code'],line=line,result='限定结论',replacement=updated,
                    why='原行方向重复，不能自行指定相反方向' if refs else '证据完整性须经复核',evidence=refs))

def restore(p,r):
    from atlas.claims import reason,numbers
    if not r['analysis']['decision']['nodes']:
        r['conditions15']=[]
        return
    data={x['id']:x for x in p['items']}
    signs={k:list(directions(k,expanded_rows(x))) for k,x in data.items()if x['kind']=='table'}
    for n in r['nodes']:
        if not n.get('proof') and not n.get('edited'):
            check_locations(n,[v for k in n['ids'] for v in signs.get(k,[])],r)
    targets={n['ids'][0]:n for n in r['nodes'] if len(n['ids'])==1 and not n.get('proof') and
             n['title']==data[n['ids'][0]]['title'] and not n.get('edited')}
    records=[]
    for k,row,name,a,b in paired(r['analysis']['decision']['nodes']):
        if k not in targets:continue
        n=targets[k]
        body=''.join(n['body'])
        if any(name in para and RISK.search(para) and CHOICE.search(para)for para in n['body']):continue
        grid=expanded_rows(data[k])
        check(all(v['text'] in grid[row-1][v['col']-1] for v in (a,b)),'方案条件与所引原行不符')
        text=name+'的方案受以下条件限制。'+a['text']+b['text']
        if reason(text,numbers(''.join(grid[row-1]))) or text in body:continue
        n['body'].append(text)
        records.append(dict(k=k,code=n['code'],rows=[row],cols=[1,a['col'],b['col']],text=text,
                            formula='同一对象相邻列中的约束和决策原句'))
    r['conditions15']=records
