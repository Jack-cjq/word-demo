"""Post-review checks for transposed changes, over-generalisation and unsupported duration."""
from decimal import Decimal
import re
from atlas.claims import sentences
from studio.rows import expanded_rows
from ten.checks import num

def rate_rows(grid):
    """Pair every rate with its own column, even when a series has mixed signs."""
    h=grid[0]
    if not 4<=len(h)<=10 or not all(h[2:]) or len(set(h[2:]))!=len(h)-2:return []
    lines=[]
    for i,row in enumerate(grid):
        if i<3 or row[1]!='变化率':continue
        a,b=grid[i-2:i]
        if not a[0] or not a[0]==b[0]==row[0] or not a[1] or not b[1] or a[1]==b[1]:return []
        if not all(num(v)for v in a[2:]+b[2:]):return []
        if not all(re.fullmatch(r'[-+]?\d+(?:\.\d+)?%',v)for v in row[2:]):return []
        label=re.split(r'（|\(',a[0])[0]
        values='；'.join(key+'由'+x+'变为'+y+'，表列变化率为'+v for key,x,y,v in zip(h[2:],a[2:],b[2:],row[2:]))
        lines.append(f'{label}按{a[1]}、{b[1]}的先后顺序对照（沿用表列单位），{values}。')
    if lines:lines.append('各列为不同对象的分期对照，不能把相邻两列的变化率解释为同一对象随时间升降。')
    return lines

def area_bins(grid):
    if not 4<=len(grid)<=14 or len(grid[0])!=7:return []
    h,u=grid[:2]
    if h[1] not in ('无工程','实施前','建设前','工程前') or h[3] not in ('工程后','实施后','建设后','有工程'):return []
    if '变化'not in h[5] or not u[1:3]==u[3:5]==u[5:7] or '面积'not in u[1] or u[2]!='%':return []
    data=grid[2:]
    if len({r[0]for r in data})!=len(data):return []
    lines=[]
    for row in data:
        if not row[0] or re.search('合计|总计',row[0]) or not all(num(v)for v in row[1:]):return []
        a,b,c,d,e,g=map(Decimal,row[1:])
        if c-a!=e or d-b!=g:return []
        lines.append(f'{row[0]}组由{a}变为{c}（差额{e}），占比由{b}%变为{d}%（相差{g}个百分点）')
    return [f'以{h[1]}为基准，对照{h[3]}的{u[1]}及占比，差额按后者减前者计算。按{h[0]}分组，'+'；'.join(lines)+'。',
        '分组面积的增减反映各区间的空间占比变化。仅凭汇总面积，不能确定同一位置的变化方向和幅度，需按相同边界叠加两期原始数据。']

BOUNDARIES=[
    (r'(?:合规性|符合性).{0,12}(?:取决于|依赖).{0,36}(?:监测|浓度|阈值|单项)', '单项监测不能证明整体合规'),
    (r'(?:造成|导致|引起|致使).{0,16}(永久丧失|永久消失|不可逆破坏)', '永久性损失需长期证据'),
    (r'(?:(?:峰值|时刻|小时|分钟|扩散|作业).{0,100}(?:慢性暴露|急性胁迫|长期暴露)|直接决定.{0,16}风险等级)', '单次观测不能确定暴露时长或风险等级'),
    (r'水位.{0,60}(?:高估|低估)流速', '水位误差不能推断流速偏差'),
    (r'流量波动.{0,14}剥离.{0,22}因果', '观测波动不足以分离因果关系')
]
PREFIX=re.compile(r'^(?:反例检验|替代解释|检验方法|验证方法|判断调整|现场判别|调整建议)[：:]')

def constrain(p,r):
    items={x['id']:x for x in p['items']}
    evidence=p['brief']+str(p['items'])
    for n in r['nodes']:
        if n['proof'] or n.get('edited'):continue
        k=n['ids'][0] if len(n['ids'])==1 else None
        if k in n['assets'] and items[k]['kind']=='table' and not r['stats'][k]:
            grid=expanded_rows(items[k])
            pairs=rate_rows(grid) or area_bins(grid)
            if pairs:
                r['veto'].append(dict(code=n['code'],line=''.join(n['body']),reason='按原表分组和符号逐项对照，避免错列或越界解释'))
                n.update(body=pairs,proof=True)
                continue
        result=[]
        for para in n['body']:
            keep=[]
            for line in sentences(para):
                blocked=''
                for exp,why in BOUNDARIES:
                    hit=re.search(exp,line)
                    if not hit or hit[0] in evidence:continue
                    if re.search('无法|不宜|不能|尚需证明|未必|不足以',line[:hit.start()+1]):continue
                    blocked=why
                    break
                if blocked:
                    r['veto'].append(dict(code=n['code'],line=line,reason=blocked))
                    if '暴露时长' in blocked and '浓度' in line and '面积' in line:
                        if n['level']==1:
                            keep.append('浓度峰值用于识别局部高值，面积峰值用于筛查可能进入影响范围的受体。评价持续暴露还需将受体位置与浓度过程线叠加，核实超出相应判据的连续时间。')
                        elif n['title']=='综合研判':
                            keep.append('受体附近应分别核对最大浓度出现时的作业状态以及影响面积最大时的扩散边界。')
                    elif '单项监测' in blocked and n['level']==1:
                        keep.append('工程范围应先与适用的规划边界叠图核对。监测结果可用于调整作业强度和防护要求，不能替代选址及规划符合性论证。')
                else:keep.append(PREFIX.sub('',line))
            if keep:result.append(''.join(keep))
        n['body']=result
