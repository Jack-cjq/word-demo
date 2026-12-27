"""Last proof before publication. Repair scope with literal table relations, never add a project assumption."""
import re
from decimal import Decimal
from atlas.claims import sentences
from ten.checks import num,fmt
from settings import check

SUPPRESS=[
 (r'(?:国家|区域|行业|地方|当地|省级|相关)[^，。；《》]{0,9}(?:战略|规划|政策)(?:推动|明确|支持|强调|要求|鼓励|部署|提出)|(?:符合|满足)[^，。；]{1,14}原则','没有可定位的政策原文或适用条款'),
 (r'(?:风险不可控|土地利用矛盾突出|缺乏具体防控措施描述|当地规划资料缺失)','总体性判断缺少证据'),
 (r'^(?!.*(?:需|应|须|是否|核查|复核|核实|无法|不能|不一定|待|条件|前提)).*(?<!不)(?<!是否)(?<!需)(?<!应)(?<!未)(?<!须)(?<!能否)(?:符合|满足|达到)[^，。；]{0,15}(?:要求|标准|规范|规定|限值|监管条件|政策导向)','未逐条核实的规范性判断'),
 (r'(?:不需|无需)(?:再|额外|另行|新增|增加|增设|采取)|(?:已能|已|看似)?满足(?:国家|相关|当地|现行|夜间噪声控制|相应|环境质量|排放|噪声)?(?:的)?(?:标准|限值|排放要求|控制要求)|(?:符合|达到)(?:现行|相应|相关|排放|国家|环境质量)(?:标准|限值)|能够达标|均可达标|稳定达标|可达标排放','标准适用范围和限值须单独核实'),
 (r'(?:具体|相应|相关|详细).{0,10}(?:未明确给出|未提供)|(?:数据|指标|数值)缺失|无需额外工程|仅知介于|无需额外|(?:预测|叠加).{1,16}维持现状水平','资料范围与证据不足'),
 (r'^(?:为落实|根据|按照|依据)?(?:国家|全国|地方|我国|省级|当地|区域|行业|各级|[一-龥]{2,4}省)[^，。；《》]{1,19}(?:规划|政策|行动方案|意见|法律法规|纲要)(?:明确|提出|规定|指出|要求|部署|强调|鼓励|将)','政策陈述缺少经核查的完整文件名'),
 (r'Q值.{0,35}(?:事故概率|等级|重大危险源)|Q[<＜].{0,12}重大危险源|高敏感、低风险源|（M）确定','单项指标不能独自证明风险性质或等级'),
 (r'(?:压缩|改变|降低|提高).{0,7}(?:污染物|扬尘|废气)的?排放空间|(?:浓度|排放量)可能接近.{0,8}标准限值','环境质量与源强不能直接互推'),
 (r'这使得无法直接评估|^由此可见本工程|^由上表可知|^根据上述信息|本批次|依据上述数据|(?:[表图]|材料)[tT]\d+','残留的上下文或内部编号'),
 (r'(?:资料|表格|数据|输入)中?未(?:明确|列出|显示|提供)|(?:由此|这)表明[^。]{0,30}(?:一定|必定|必然)','证据范围超出单表'),
 (r'验收合格|均达到标准|完全可控|满足所有|符合全部|必然造成','结论未核实')]

def direct_read(x):
    grid=x['grid']
    out=[]
    # Paired classification headers describe a correspondence, never a site classification.
    if len(grid)>=2 and 3<=len(grid[0])<=10 and '等级' in grid[1][0] and re.search('潜势|类别|分类|等级',grid[0][0]):
        a,b=grid[:2]
        if all(a+b) and max(map(len,a+b))<20:
            pattern='，'.join(v+'对应'+re.sub(r'(?<=[一-龥])[a-z]$','',w) for v,w in zip(a[1:],b[1:]))
            out.append(dict(text=f'{a[0]}与{b[0]}的对应关系为{pattern}。判别时须先确定前一项的取值及依据，再按对应关系选取工作要求。该分级关系本身不能确定本工程所属等级。',method='分级行列对应',rows=[1,2],columns=list(range(1,len(a)+1))))
    head=grid[0]
    for n,header in enumerate(grid[:-1]):
        obj=next((i for i,v in enumerate(header) if '目标名称'in v),None)
        t=next((i for i,v in enumerate(header) if re.match('到达时间|抵达时间',v)),None)
        if obj is None or t is None:continue
        series=[(j,row[obj],row[t]) for j,row in enumerate(grid[n+1:],n+2) if row[obj] and re.fullmatch(r'\d+h(?:\d+min)?|\d+(?:\.\d+)?',row[t])]
        if not 2<=len(series)<=16:continue
        text='；'.join(name+'的列示值为'+v for j,name,v in series)
        out.append(dict(text=f'按{header[t]}逐项核对，{text}。对列值为零、持续或缺测的记录，应分别核实计算起点、模拟终止时刻及监测记录，不能将到达时间直接视作持续时间。',method='按受体分列到达时刻',rows=[j for j,a,v in series],columns=[obj+1,t+1]))
    pct=[j for j,h in enumerate(head) if re.search('百分比|占比',h) and '%'in h]
    if len(pct)==2 and len(grid)>4 and all(row[0] and len(row[0])<=80 and not re.search('合计|平均|总计|小计',row[0]) and all(num(row[j]) for j in pct)for row in grid[1:]):
        peaks=[]
        for j in pct:
            vals=sorted([(Decimal(row[j]),i,row[0])for i,row in enumerate(grid[1:],2)],reverse=True)
            if vals[0][0]>100 or vals[-1][0]<0 or vals[0][0]==vals[1][0]:continue
            v,i,name=vals[0]
            label=re.sub(r'[\n （(%)）]','',head[j])
            peaks.append((i,label+'最高的是'+name+'，为'+fmt(v)+'%'))
        if len(peaks)==2:
            conclusion='两项指标指向同一类别' if peaks[0][0]==peaks[1][0] else '两种统计口径下占比最高的类别不同'
            out.append(dict(text='；'.join(a for i,a in peaks)+'。'+conclusion+'，评价组成特征时应分别列示，不能直接用其中一项替代另一项。',method='双指标分别按比例排序',rows=[i for i,a in peaks],columns=[1]+[j+1 for j in pct]))
    if len(head)>5 and head[-1].strip()in ('合计','总计') and '单位'in head and '名称' in ''.join(head):
        j=head.index('单位')
        key=next(i for i,s in enumerate(head) if '名称'in s)
        if j>=len(head)-3 or key>=j or not all(head[j+1:-1]):return out
        valid=[];bad=[];incomplete=[]
        for i,row in enumerate(grid[1:],2):
            if not num(row[-1]) or not row[key]:continue
            if any(not num(n)for n in row[j+1:-1]):
                incomplete.append(i);continue
            summed=sum(Decimal(n) for n in row[j+1:-1])
            (valid if summed==Decimal(row[-1]) else bad).append(i)
        rows=valid+bad+incomplete
        if valid:
            s=f"按各自计量单位逐项复算，{len(valid)}条记录的分列数值之和与合计栏相符。"
            if bad:s+=f"另有{len(bad)}条完整记录的合计存在差异，应复核取舍精度及计量边界。"
            if incomplete:s+=f"有{len(incomplete)}条记录含空白或非数值分项，未将其折为零参与加总。"
            out.append(dict(text=s,method='横向逐项求和，与合计列对照',rows=sorted(rows),columns=list(range(j+2,len(head)+1))))
        for i in incomplete:
            row=grid[i-1]
            cells=[head[t]+'为'+row[t]+row[j] for t in range(j+1,len(head)-1) if num(row[t]) and Decimal(row[t])]
            if 1<len(cells)<5 and len(row[key])<28:
                s=f'{row[key]}一项，分列数据中'+ '、'.join(cells)+f'，合计栏为{row[-1]}{row[j]}。未列值的部位应结合设计清单核定。'
                out.append(dict(text=s,method='按表头定位有记录的分项',rows=[i],columns=list(range(key+1,len(head)+1))))
                break
    from eleven.subtotals import check_groups,reconcile_rates,price_checks
    from eleven.paired import differences
    return out+check_groups(x)+reconcile_rates(x)+price_checks(x)+differences(x)

def polish(p,r):
    idx={x['id']:x for x in p['items']}
    for g in r['groups']:
        for k in g['ids']:
            facts=direct_read(idx[k])
            if not facts:continue
            r['stats'][k].extend(v for v in facts if v not in r['stats'][k])
            if facts[0]['method']in ('分级行列对应','按受体分列到达时刻') or facts[0]['method']=='双指标分别按比例排序' and len(''.join(g['units'][k]))>500:
                r['veto'].append(dict(code=g['code'],line=''.join(g['units'][k]),reason='改用原表逐项对应或排序结果'))
                g['units'][k]=[facts[0]['text']]
        if not g['parts']['synthesis']:
            for field in ('effect','action'):
                if g['parts'][field]:
                    g['parts']['synthesis']=[g['parts'][field].pop(0)]
                    break
        check(g['parts']['synthesis'],'专题复核后无有效论据 '+g['code'])

def finalize(r,p=None):
    context='' if not p else p['name']+p['brief']+str(p['items'])+''.join(a['meaning']for a in r['research']['sources'])
    zones=['生态保护红线','生态屏障','能源基地','示范基地','国家级开发区','示范园区','永久基本农田','国家级产业园']
    groups=r['groups']
    # Synthesis can cite the linked evidence used by the group's reviewer.
    for n in r['nodes']:
        if n['level']==1 or n['title']=='综合研判':
            chapter=int(n['code'].split('.')[0])
            related=[a['k']for g in groups if g['chapter']==chapter for a in g['links'][:2]]
            n['ids']=list(dict.fromkeys(n['ids']+related))
    for n in r['nodes']:
        if n['proof']:continue
        keep=[]
        for para in n['body']:
            lines=[]
            for s in sentences(para):
                issue=next((why for exp,why in SUPPRESS if re.search(exp,s)),None)
                if p and any(w in s and w not in context for w in zones) and not re.search('需核|核查|若|是否|确认',s):
                    issue='规划区位或区域定位未经材料确认'
                if issue:r['veto'].append(dict(code=n['code'],line=s,reason=issue))
                else:lines.append(s)
            if lines:keep.append(''.join(lines))
        n['body']=keep
    for i,n in enumerate(r['nodes']):
        if n['body'] or n.get('container'):continue
        kids=[k for k in r['nodes'][i+1:] if k['code'].startswith(n['code']+'.') and k['body'] and not k['proof']]
        candidates=[k for k in kids if len(k['body'])>=2]
        if candidates:
            n['body']=[candidates[0]['body'].pop(0)]
            continue
        check(kids,'该节无有效正文，需要重新审阅 '+n['code'])
        # The heading is a structural parent, with detailed discussion directly below.
        n['container']=True
