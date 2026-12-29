"""Source-scoped evidence graph and constrained maximum coverage over complete evidence units."""
from collections import defaultdict,Counter
import re
from studio.rows import expanded_rows
from fifteen.calculate import extend
from fifteen.logic import ROUTES
from ten.checks import num

KINDS={'变更':'取消|不实施|不予|不再|暂缓|不设|无.{0,4}工程|放弃|改为|调整为|迁建|替代|避让',
       '约束':'限制|制约|无法|不满足|不具备|隐患|禁止|不得|完成前|前提|取决于|决定因素',
       '理由':'由于|鉴于|因此|原因|考虑到|因而|导致','措施':'落实|设置|安排|拟恢复|控制|回收|采取',
       '受体':'保护区|水源地|取水口|学校|医院|居民|居住|村庄|敏感点'}
WEIGHT=dict(变更=9,约束=7,理由=6,措施=3,受体=4,关联=2)
def candidates(idx,types):
    items=[]
    for k,meta in types.items():
        grid=expanded_rows(idx[k])
        for i,row in enumerate(grid,1):
            if i<=meta['header']:continue
            name=row[0].strip()
            if len(name)<2 or len(name)>38 or num(name) or re.search('^合计|^小计|^同左|^序号|^项目名称',name):continue
            for j,cell in enumerate(row[1:],2):
                for line in re.split('(?<=[。；！？])|\n',cell):
                    line=line.strip()
                    if len(line)<4 or len(line)>320:continue
                    tags=[a for a,b in KINDS.items()if re.search(b,line)]
                    if not tags:continue
                    items.append(dict(k=k,row=i,col=j,subject=name,tags=tags,text=line))
    return items

def select(units,cap,subjects):
    """Reserve complete sentences with exact coordinates. Reward new conditions, not repetition."""
    pool=[];seen=set()
    for v in units:
        key=(v['subject'],v['text'])
        if key in seen:continue
        seen.add(key)
        weight=1+min(3,len(subjects[v['subject']])-1)*.5
        cost=len(render(v))+1
        if cost<=cap:pool.append((v,cost,weight))
    chosen=[];covered=Counter()
    while pool and len(chosen)<12:
        def benefit(item):
            v,c,w=item
            return w*sum(WEIGHT[t]/(1+covered[v['subject'],t]) for t in v['tags'])/c**.44
        best=max(pool,key=benefit)
        v,c,w=best
        chosen.append(v);cap-=c
        covered.update((v['subject'],t)for t in v['tags'])
        pool=[x for x in pool if x!=best and x[1]<=cap]
    return chosen

def render(v):
    return f"{v['subject']}〔原表{v['k']}第{v['row']}行第{v['col']}列〕{v['text']}"

def route(g,label):
    if re.search('标准与范围|规划衔接|负面清单|符合性',g['topic']):return '技术判据'
    if re.search('方案比较|建设安排|建设规模|选址|航运需求|场址',g['topic']):return '建设取舍'
    if re.search('监测安排|应急保障|管理|措施|补偿|退役|验收|投资',g['topic']):return '处置安排'
    if re.search('现状|调查|水文与泥沙|鱼类|水质和底质',g['topic']):return '现状比较'
    return '影响路径'

def choose_method(job,g,labels,header):
    match=[
      ('事故情景|到达时间|油膜|漂移','事故路径和响应窗口','分情景比较暴露对象和到达时刻，处置时间是否有记录支持？','时差、下界和起算时刻不可混用。','泄漏源、受体坐标及调运和布设用时'),
      ('监测安排|监测计划','点位与验证条件','各阶段哪些点位已列入，频次能否验证目标，如何识别缺测？','计划不证明已经监测。','点位、因子、频次和实测记录'),
      ('水位验证|模型验证|误差分析','实测与模型偏差','同一工况下各组偏差是否同向，能否外推至其他条件？','解释方向必须与残差定义一致。','边界条件、校准方法和实测样本'),
      ('方案比较|方案优化|方案调整','方案沿革与取舍','比较原方案与本期实际布置，哪项制约使方案改变，哪些影响仍然存在？','取消施工不能推出总体影响为零。','调整依据、受体和分段边界'),
      ('退役|固体废物|固废','产生、库存及去向','产生量与处置量的时间基准是否一致，暂存及转运在何种条件下成立？','预计量不能解释为已处置量。','台账、库存和交接记录'),
      ('生态流量|下泄水温','调度过程与敏感期','相同月份的下泄与天然过程差异在哪个时期改变受体条件？','不同月份和不同工况不可混算。','水文年份、调度曲线和敏感期')]
    for pat,title,ask,limit,request in match:
        if re.search(pat,g['topic']+' '+labels):
            return dict(scope='通用',domain=g['topic'],title=title,ask=ask,limit=limit,request=request,weight=30)
    for v in job['cards']:
        if '浓度峰值' in v['ask'] and '浓度' not in header:continue
        if '生物量' in v['ask'] and not re.search('生物量|重量|质量|密度',header):continue
        return v
    return dict(scope='通用',domain=g['topic'],title='比较条件与证据边界',
                ask='同一范围内哪项差异会影响判断？',limit='不从相关性推断原因。',request='同口径基准和分项记录',weight=5)

def plan(p,idx,graph,stats):
    from fourteen.agents import mandates
    timeline=extend(idx,stats)
    mandates(p,graph,stats)
    nodes=candidates(idx,graph['types'])
    seen=set()
    for edge in graph['edges']:
        if not all(end['exact'] for end in edge['ends']):continue
        for end in edge['ends']:
            k,i=end['k'],end['row']
            key=(edge['object'],k,i)
            if key in seen:continue
            seen.add(key)
            row=expanded_rows(idx[k])[i-1]
            line=idx[k]['title']+'　'+'、'.join(a+'='+v for a,v in zip(idx[k]['grid'][0],row) if a and v)
            if len(line)>235:continue
            nodes.append(dict(k=k,row=i,col=end['col'],subject=edge['object'],tags=['关联'],text=line))
    by=defaultdict(set)
    for row in nodes:by[row['subject']].add(row['k'])
    edges={name:sorted(keys)for name,keys in by.items() if len(keys)>1}
    graph['decision']=dict(nodes=nodes,links=edges,times=timeline)
    for g in p['plan']:
        code=g['code'];ids=g['ids'];job=graph['plan'][code];m=graph['mandates'][code]
        primary=[v for v in nodes if v['k'] in ids]
        names={v['subject'] for v in primary}
        pool=[v for v in nodes if v['subject'] in names]
        own=select(primary,670,by)
        cross=select([v for v in pool if v['k'] not in ids],420,by)
        labels='、'.join(idx[k]['title']for k in ids)
        header=' '.join(' '.join(z)for k in ids for z in idx[k]['grid'][:2])
        best=choose_method(job,g,labels,header)
        job['cards']=[best]+[c for c in job['cards'] if c['title']!=best['title'] and
             ('浓度峰值' not in c['ask'] or '浓度' in header)][:3]
        path=route(g,labels)
        critical=bool(re.search('水源|保护区|风险|事故|应急|危险|方案|验证|标准|敏感|达标|验收|下泄|工频|预测|排口|生态流量|排放|扰动|环境质量',labels+g['topic']))
        risk='关键' if critical else '重点' if (cross or len(ids)>2 or len(primary)>6) else '常规'
        lead='、'.join(dict.fromkeys(x['subject'] for x in own[:2]))
        target=(lead+'等对象' if lead else idx[ids[0]]['title'][:35])
        job['question']='围绕'+target+'，'+best['ask']+(' 关注'+'、'.join(p['scope'])+'。' if p.get('scope') else '')
        job['deep']=critical or (risk=='重点' and any('变更'in x['tags'] or '约束'in x['tags']for x in own))
        if job['deep'] and len(job['cards'])==1:
            job['cards'].append(dict(best,title='反向情景及判断边界',ask='什么条件足以改变本节结论？'))
        objective=[job['question'],ROUTES[path],best['limit']]
        m.update(objectives=objective,conditions=[best['request']],counter=[best['limit']],priority=m['priority']+10*critical,
                 route=path,risk=risk,pack=own+cross,dependencies=sorted(names&edges.keys()),
                 depends=sorted(set(m['depends'])|{v['k']for v in cross}))
        for k,a in job['allocation'].items():
            a['granted']=list(dict.fromkeys(a['targets']+['判定依据']))
            a['chars']=min(550,160+25*len(a['targets'])+min(125,10*len(stats[k]))+35*critical)
        job['signals']=[dict(k=k,text=s['text']) for k in ids for s in stats[k]
                        if re.search('方向|边界|差额|反向|隔离|峰值|变化|贡献|时差',s['method'])][:5] or job['signals']
        job['decision']={key:m[key] for key in ('risk','route','pack')}
    return graph
