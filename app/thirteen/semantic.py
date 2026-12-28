"""Column semantics and diverse, cost-bounded row selection. Row numbers are one-based."""
import re
from collections import Counter, defaultdict
from decimal import Decimal
from studio.rows import expanded_rows
from ten.checks import num
from atlas.claims import amounts,terms

ROLES=[
 ('时间','年份|时期|年度|日期|月份|时刻|时间|时段'),
 ('场景','工况|情景|方案|季节|阶段|频率'),
 ('受体','点位|断面|采样点|敏感点|保护目标|站名|样点'),
 ('位置','位置|河段|分区|路段|区域|方位|坐标'),
 ('判据','限值|标准值|判据|阈值'),
 ('相对量','占比|百分比|比例|构成比'),
 ('响应','措施|处置|去向|建议|责任|频次'),
 ('对象','工程名称|对象|名称|类别|种类|编号|项目|序号|设备名')]
DOMAINS=[
 ('扩散','扩散|漂移|浓度场|等值线|悬浮物|超标范围'),
 ('用地','占用|占地|用地|恢复面积|扰动面积|复垦|淹没'),
 ('方案','方案|优化|比选|变更|调整情况'),
 ('排放','浓度|排放|负荷|废气|废水|源强'),
 ('生态','生态|物种|生物|植被|鱼|种群|群落|栖息'),
 ('受体','敏感|保护目标|取水口|保护区|居民'),
 ('监测','监测|现状|调查|采样|断面|测值'),
 ('预测','预测|计算|验证|模拟|情景|工况'),
 ('风险','事故|应急|风险|危险|溢油'),
 ('声环境','噪声|声级|声环境'),
 ('调度','水温|流量|水位|供水|需水|水量'),
 ('实施','管理|验收|措施|投资|补偿|处置|监测计划|恢复'),
 ('规范','标准|功能区|分级|区划|适应性|规划符合'),
 ('设计','设计|参数|施工|规模|容量|布置|工程量')]
def describe(x):
    rows=expanded_rows(x)
    title=x['title']
    n=1
    for row in rows[1:3]:
        if not any(v=='同左' for v in rows[n-1]) and row[0]!=rows[n-1][0]:break
        if any(num(v) for v in row):break
        if not any(v and v!='同左' for v in row[1:]):break
        n+=1
    columns=[]
    for j,col in enumerate(zip(*rows[:n]),1):
        labels=[]
        for i,v in enumerate(col):
            if v=='同左':
                v=next((s for s in reversed(rows[i][:j-1]) if s!='同左'),'')
            if v:labels.append(re.sub(r'\s+','',v))
        name=' / '.join(dict.fromkeys(labels))
        unit=re.findall(r'[（(]([^()（）]{1,20})[)）]',name)
        numeric=sum(num(row[j-1]) for row in rows[n:])
        role=next((r for r,pat in ROLES if re.search(pat,name) and
                   (not numeric or r in ('判据','相对量') or re.fullmatch(pat,name))),None)
        if not role:role='量值' if numeric else '说明'
        columns.append(dict(column=j,name=name[:130],unit=unit[-1] if unit else '',role=role,numeric=numeric,
            denominator='待核分母' if role=='相对量' else ''))
    topics=[r for r,pat in DOMAINS if re.search(pat,title)]
    if not topics:topics=[r for r,pat in DOMAINS if re.search(pat,' '.join(rows[0]))]
    stage=re.findall('施工期|运行期|运营期|退役期|枯水期|丰水期|平水年|特枯水年|丰水年',title)
    return dict(title=title,header=n,columns=columns,domains=topics,stage=stage,
                periods=re.findall(r'(?:19|20)\d\d',title),
                status=next((v for v in ('预测','监测','调查','拟建','设计','规划','计划','估算') if v in title),'待核'))

def select(x,stats,lead,cap,meta):
    grid=expanded_rows(x)
    lines={i:'｜'.join(row) for i,row in enumerate(grid,1)}
    features=defaultdict(set)
    seq=defaultdict(list)
    words,values=terms(lead),amounts(lead)
    start=meta['header']
    chosen=set(range(1,start+1))
    cap-=sum(len(lines[i])+1 for i in chosen)
    for i,row in enumerate(grid,1):
        if i<=start:continue
        fs=features[i]
        fs.add(('分段',i*6//len(grid)))
        if words&terms(lines[i]) or values&amounts(lines[i]):fs.add(('线索',i))
        for col,v in zip(meta['columns'],row):
            if not v or v=='同左':continue
            j=col['column']
            if num(v) and col['role'] in ('量值','相对量'):
                seq[j].append((Decimal(v),i))
            elif (j<=3 or col['role'] in ('时间','场景','受体','位置')) and len(v)<=35:
                fs.add(('对象',j,v))
    for j,points in seq.items():
        if len(points)<3:continue
        points.sort()
        for q in range(5):
            val=points[(len(points)-1)*q//4][0]
            for v,i in points:
                if v==val:features[i].add(('边界' if q in (0,4) else '分位',j,q))
    for t in stats:
        if len(t['rows'])<=6:
            for i in t['rows']:features[i].add(('依据',i))
    weights=dict(分段=3,线索=2,对象=4,边界=7,分位=2,依据=6)
    used=Counter()
    while cap>0:
        opts=[i for i in features if i not in chosen and len(lines[i])+1<=cap]
        if not opts:break
        def gain(i):
            return sum(weights[f[0]]/(1+used[f])**2 for f in sorted(features[i]))/(len(lines[i])+1)**.6
        i=max(opts,key=gain)
        chosen.add(i)
        used.update(features[i])
        cap-=len(lines[i])+1
    keep=sorted(chosen)
    return '仅列相关原行，未选行不得推定为空。\n'+'\n'.join(lines[i] for i in keep),keep
