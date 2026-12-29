"""Apply source-format checks after synthesis, without reinterpreting a blank as zero."""
import re
from atlas.claims import sentences
from studio.rows import expanded_rows
from twelve.analysis import ranked_rows

AXIS=re.compile(r'(?:[1-9]|1[0-2])月?')
TIME=r'(?:进度表|进度计划|工期|月份|月栏|施工时段|时间维度|时间分布|进度记录|时间轴|施工时间|施工安排)'
MISSING=r'(?:空白|全空|为空|未标注|没有|缺失|缺乏|缺少|缺项|断层|未列|无进度|未给)'
OVERREACH=re.compile(TIME+'.{0,40}'+MISSING+'|'+MISSING+'.{0,40}'+TIME)
NOTE='上传表格的月份栏未读到可供配对的工序标记。横道线、底色等图形信息可能未转入单元格，不能据此认定原计划未安排施工。应对照原进度图或逐项起止日期，核定同时作业的范围及持续时间。'

def blank_axis(x):
    if x['kind']!='table' or not re.search('进度|工期|时序|横道|施工计划',x['title']):return False
    grid=x['grid']
    for i,h in enumerate(grid[:4]):
        cols=[j for j,v in enumerate(h) if AXIS.fullmatch(v.strip())]
        if len(cols)<4 or cols[0]==0 or cols[-1]-cols[0]+1!=len(cols):continue
        data=[r for r in grid[i+1:]if any(s.strip() for s in r[:cols[0]])]
        return bool(data) and all(not r[j].strip() for r in data for j in cols)
    return False

def redundant(items):
    """Suppress a coarser peak check only when both cells, values and times agree."""
    rich=[v for v in items if v['method']=='按作业对象定位浓度与面积峰值']
    def pairs(s):
        return re.findall(r'(?:最大值|峰值)为([\d.]+)，(?:对应|见于)([\d.]+(?:min|h))',s)
    return {v['text'] for v in items if v['method']=='同工况下分别定位浓度与面积峰值'
            and len(pairs(v['text']))==2 and any(v['rows']==t['rows'] and set(v['columns'])<=set(t['columns'])
                and pairs(t['text'])==pairs(v['text'])for t in rich)}

def rank_problem(line,ranking):
    if not ranking or not re.search('居首|首位|占优|最高|第一',line):return ''
    if re.search('相比|相较|比较而言|对比|两者之间|相对于|仅限',line):return ''
    _,_,left,right,data=ranking
    aliases={'尾数':['数量'],'重量':['生物量']}
    for j,label in enumerate((left,right),1):
        values={row[0]:row[j] for row in data}
        peak=max(values.values())
        if not peak:continue
        metric='(?:'+'|'.join(map(re.escape,[label,*aliases.get(label,[])]))+')'
        names='|'.join(map(re.escape,sorted(values,key=len,reverse=True)))
        pattern='('+names+')的?(?:在|按)?'+metric+'(?:上|占比|比例)?(?:为|达|居|排名|位列|占据)?(?:[0-9.]+[%％])?(?:居首|首位|占优|最高|第一)'
        for clause in re.split('[，。；]',line):
            if re.search('若|假设|是否|并非|并列|相比|相对|之间|未必|或许|可能|不一定|分别|仅在|其中|较之|局部|之内',clause):continue
            match=re.search(pattern,clause)
            if match and values[match[1]]<peak:
                return f'{match[1]}的{label}占比为{values[match[1]]}%，低于同列最高值{peak}%，未据此认定其领先'
    return ''

def qualify(p,r):
    from twelve.bounds import constrain
    from twelve.ambiguity import filter_overreach
    if p.get('edition') in (13,14,15):
        from thirteen.trim import trim
        trim(p,r)
    filter_overreach(p,r)
    constrain(p,r)
    ranks={x['id']:ranked_rows(expanded_rows(x))for x in p['items'] if x['kind']=='table'}
    for n in r['nodes']:
        if not n['proof'] or len(n['ids'])!=1:continue
        repeats=redundant(r['stats'][n['ids'][0]])
        if repeats:
            n['body']=[s for s in n['body'] if s not in repeats]
            for text in sorted(repeats):
                r['veto'].append(dict(code=n['code'],line=text,reason='相同工况和峰值已在细分核算中列示'))
    keys={x['id']for x in p['items'] if blank_axis(x)}
    for n in r['nodes']:
        if n['proof'] or not n['body'] or n.get('edited'):continue
        rank=ranks.get(n['ids'][0]) if len(n['ids'])==1 else None
        schedule=bool(keys and (not n['ids'] or keys.intersection(n['ids'])))
        if not rank and not schedule:continue
        result=[]
        for para in n['body']:
            keep=[]
            for s in sentences(para):
                issue=rank_problem(s,rank)
                if schedule and OVERREACH.search(s):issue='月份空格无法证明原进度表缺少安排'
                if issue:
                    r['veto'].append(dict(code=n['code'],line=s,reason=issue))
                else:keep.append(s)
            if keep:result.append(''.join(keep))
        if keys.intersection(n['assets']):result.insert(0,NOTE)
        n['body']=result
