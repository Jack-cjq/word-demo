"""Select independent questions from available evidence, not a project or chapter ID."""
import re
from eleven.relations import pair,evidence

def leads(x,draft,source,budget):
    """Draft proposes records. Only original cells go forward to the author."""
    from studio.rows import expanded_rows
    from atlas.claims import amounts,terms
    cells=['｜'.join(row) for row in expanded_rows(x)[1:]]
    values=amounts(''.join(draft))
    words=terms(''.join(draft))
    ranks=[]
    for i,row in enumerate(cells):
        if row in source or len(row)>budget:continue
        weight=5*len(values&amounts(row))+len(words&terms(row))
        if weight:ranks.append((weight,i))
    chosen=[]
    for _,i in sorted(ranks,reverse=True):
        if len(cells[i])+1<=budget:
            chosen.append(i)
            budget-=len(cells[i])+1
    return ['\n'+cells[i] for i in sorted(chosen)]
QUESTIONS=[
 ('预测|模拟|计算|工况|扩散|情景','控制工况与外推范围','区分输入、边界与响应。哪项观测可检验模型，改变哪项边界会让结果失效？峰值、持续时间与空间范围是否指向同一控制情景？'),
 ('投资|经费|估算|费用|概算','费用口径与措施覆盖','将实物量、计价范围与执行周期对读，检查一次性投入能否代表持续保障，哪些支出可能重叠或漏列？'),
 ('比选|优化|调整|方案','方案取舍与剩余约束','区分被取消、转移和仍保留的活动，比较替代方案将影响从哪一对象转向何处，指出比较成立的共同基准。'),
 ('标准|限值|等级|分级|区划|规划|指南','适用条件与判定顺序','哪些先决条件决定适用条款，缺哪一项就不能套用，列明核对的次序。分级规则并不等于项目等级。'),
 ('计划|监测|验收|管理|应急','核实手段与响应条件','将异常发现、信息传递、现场动作和效果验证区分开，指出可观察的信号和核查责任，计划不能证明已经落实。'),
 ('年|月|季度|[丰枯]水|昼间|夜间|季节|时期','时段差异与可比性','识别不随总体方向变化的时段或样点，区分季节、观测频次、统计时长和真实变化。'),
 ('调查|分布|监测点|断面|采样|现状|样本','样本代表性与空间差异','对照不同位置的记录，确认取样条件、统计分母与覆盖边界，检验局部特征能否外推。'),
 ('数量|面积|占地|工程量|施工|布置|规模|工艺','活动范围与影响传递','把工程量拆到具体工序和受体，辨认临时与长期作用，说明影响沿什么介质传递、在哪种条件下可能中断。')]

def strategy(g,idx,edge):
    topics=' '.join(idx[k]['title'] for k in g['ids'])
    fields=' '.join(' '.join(idx[k]['grid'][0]) for k in g['ids'])
    ranked=sorted(QUESTIONS,key=lambda t:3*len(re.findall(t[0],topics))+len(re.findall(t[0],fields)),reverse=True)
    choices=[(title,q) for pat,title,q in ranked if re.search(pat,topics+fields)]
    choices.append(('证据适用边界','哪项记录最能支持本专题判断，哪种替代解释仍不能被排除？怎样通过独立证据区分？'))
    title,q=choices[0]
    guide=f"""按证据回答，资料简单时从简。主问题：{q}
每个 t 的首段用独立短句将具体对象或工况与原单位、原值绑定。次段分析一处能改变决策的差异或例外，不重复表头。比较前检查单位、时段和统计范围。
synthesis 选择一项会改变评价判断的实际差异，交代比较的前提，不预设冲突。effect 逐步解释证据、作用路径及可能的另一种解释。action 针对这种解释，给出可区分两者的核验步骤、触发条件和结果不符时的处置。三项分工，不反复复述同一现象。"""
    if edge:
        guide+=f"""
bridge 单独讨论下列两处涉及“{edge['object']}”的记录。写出对象全称。结合该对象在两处的实测、设计或管理要求，解释具体判断受什么限制。说明补测何种指标或查验哪份记录可以排除歧义。仅依据下列两条，不引入新的数量，不把同名直接认作同一情景。若只是名称相近且无分析价值，写“不关联”。不复述前面论点。
{evidence(edge,idx)}"""
    return title,guide

def prepare(p,items):
    from eleven.relations import graph,assign
    edges=graph(p)
    chosen=assign(p,edges)
    result={}
    for g in p['plan']:
        code=g['code']
        edge=chosen.get(code)
        title,guide=strategy(g,items,edge)
        links=[]
        if edge:
            k=next(k for k in pair(edge) if k not in g['ids'])
            links=[dict(k=k,score=edge['score'],objects=[edge['object']],terms=[],ends=edge['ends'])]
        result[code]=dict(edge=edge,title=title,guide=guide,links=links)
    return result,edges
