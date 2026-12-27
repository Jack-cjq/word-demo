"""Plan from source cells, measured differences and cross-chapter dependencies."""
import re
from eleven.relations import graph,assign
from eleven.strategy import QUESTIONS
from eleven.chains import paths
from ten.catalog import TOPICS

# Searchable method and review cards. No historical project text or numerical values.
CARDS=[
 ('负荷|排放|速率|污染源','源强与受体响应','核对流量与运行时长，检查峰值工况和年负荷控制对象是否一致。','出口浓度不可直接代替受体暴露值。'),
 ('排序|构成|比例|占比','统计口径对主要对象的影响','比较不同权重下排序发生变化的对象，检查分母、样本构成和空间范围。','样本相对组成不能直接代表资源总量或变化原因。'),
 ('差额|面积|用地|恢复|平衡','占用边界与恢复条件','区分永久占用、临时扰动和可恢复范围，核对空间重合与分区收支。','数值相减不能证明存在未落实的措施。'),
 ('残差|模拟|预测|工况|峰值','控制情景与模型适用性','对比峰值、影响范围和持续时段，提出反例检验外推条件。','观测时刻不等于启停持续时间，拟合偏差不能支持无条件外推。'),
 ('方案|比选|优化|有无工程','替代方案与影响转移','限定相同阶段、边界和计量单位，查明变化来自范围调整还是措施本身。','分段数量不可代替全线合计。'),
 ('总数|事故|应急|情景|风险','发生条件与响应能力','核对情景、受体到达时间、调运与响应窗口之间缺少的环节。','等级判据不能代替项目定级，库存不能代替现场可用量。'),
 ('标准|分级|规划|功能区','适用范围及条款前提','先辨认所属区域、对象及阶段，再核对适用指标和时点。','不得根据实测值倒推功能区或以规划代替实施。'),
 ('监测|评价指数|点位|断面|频数','时空代表性与监测安排','比较不同点位与时段，辨认遗漏的敏感对象、工况或窗口。','监测值、限值和指数分开核对，未检出不视为零。'),
 ('经费|预算|投资|验收|估算','措施对应与后续责任','把工程量、资金口径、执行节点与验收资料逐项对照。','预备费不能重复计入，安排经费不代表已执行。'),
 ('水温|逐月|逐年|趋势|年均','季节响应及比较基准','关注与年均方向不同的月份和变化幅度异常的区段。','共用基准的两组差额不能直接解释为彼此的差值。'),
 ('保护目标|敏感|位置|取水|分布|距离','空间路径与受体约束','对照作业位置、传播介质与敏感期，核查空间连通和保护边界。','直线距离不能替代边界叠图，位置接近不能证明暴露。')]

def method(g,idx,stats):
    names=' '.join(idx[k]['title'] for k in g['ids'])
    fields=' '.join(' '.join(idx[k]['grid'][0])for k in g['ids'])
    found=' '.join(dict.fromkeys(t['method'] for k in g['ids'] for t in stats[k]))
    def score(exp):
        return 6*bool(re.search(exp,found))+3*bool(re.search(exp,names))+bool(re.search(exp,fields))
    ranked=sorted([dict(title=t,ask=q,limit=l,weight=score(exp))for exp,t,q,l in CARDS if score(exp)],
                  key=lambda a:-a['weight'])
    if not ranked:
        choices=sorted(QUESTIONS,key=lambda row:-score(row[0]))
        _,title,question=choices[0]
        ranked=[dict(title=title if score(choices[0][0]) else g['topic']+'的评价条件',
                     ask=question if score(choices[0][0]) else TOPICS[g['topic']]['method'],
                     limit='说明结论成立所需的独立证据。',weight=1)]
    return ranked[:3]

def candidates(g,stats):
    # Priority comes from observed exceptions, not table order.
    signals=[]
    for k in g['ids']:
        for item in stats[k]:
            label=item['method']
            weight=1+4*bool(re.search('隔离|缩写|差异|反转|差额|峰值|残差|异常|配对|反向',label))
            if re.search('排序|适用|情景|基准|指标|合计|构成',label):weight+=2
            signals.append(dict(k=k,score=weight,**item))
    signals.sort(key=lambda a:-a['score'])
    chosen=[]
    for s in signals:
        if not any(s['method']==t['method'] for t in chosen):chosen.append(s)
    return chosen[:4]

def networks(p,idx):
    edges=graph(p)
    paths3=list(paths(edges,idx))
    # Fixed chapter pair support is required for a join. Preserve the evidence coordinates.
    chosen=assign(p,edges)
    return edges,paths3,chosen

def design(p,idx,stats):
    edges,routes,links=networks(p,idx)
    plan={}
    for g in p['plan']:
        k=g['code'];edge=links.get(k)
        signals=candidates(g,stats)
        cards=method(g,idx,stats)
        score=sum(v['score']for v in signals[:2])+int(bool(edge))*2
        if len(g['ids'])>=3 and len(cards)>=2:score+=2
        if any(re.search('方案|风险|预测|影响|敏感|保护|水温|噪声|工况',idx[i]['title'])for i in g['ids']):score+=3
        deep=score>=6
        anchor=signals[0]['method'] if signals else idx[g['ids'][0]]['title']
        question=f"结合“{anchor}”，"+cards[0]['ask']
        plan[k]=dict(signals=signals,cards=cards,question=question,deep=deep,score=score,edge=edge)
    return dict(plan=plan,edges=edges,routes=routes)

def audit_graph(p,r):
    from atlas.claims import sentences
    graph=r['analysis']
    reviewed={n['code']:n for n in r['nodes']}
    q=r['quality']
    q['decisions']=[]
    for g in r['groups']:
        k=g['code'];job=graph['plan'][k]
        q['decisions'].append(dict(code=k,title=g['title'],ids=g['ids'],score=job['score'],
            deep=job['deep'],cards=job['cards'],question=job['question'],signals=candidates(g,r['stats']),
            completed=any(n['body'] and n['title']==g.get('second') and n['code'].startswith(k+'.') for n in reviewed.values())))
    q.update(work=graph['work'],candidates=len(graph['edges']),audits=r['audits'],edges=graph['edges'])
    published={s:n['code']for n in reviewed.values() for t in n['body']for s in sentences(t)}
    for item in r['audits']:
        code=published.get(item['line'])
        if code:
            item.setdefault('origin',item['code'])
            item['code']=code
        if item['status']=='待核' and code:
            q['issues'].append(dict(code=code,reason=item['why'],line=item['line']))
    for item in q['repairs']:
        if not item['accepted']:continue
        original=sentences(item['body'])
        kept=[s for s in original if s in published]
        item['retained']=bool(kept) and len(kept)==len(original)
        item['partial']=bool(kept) and not item['retained']
        item['published']=''.join(kept)
        if kept:
            item.setdefault('origin',item['code'])
            item['code']=published[kept[0]]
    for n in reviewed.values():
        if not n.get('edited'):continue
        # A manual edit must invalidate prior opinions on affected topics and their parents.
        for d in q['decisions']:
            if (set(n['ids'])&set(d['ids']) or n['code'].startswith(d['code']+'.') or n['code']==d['code']):
                d['recheck']=True
