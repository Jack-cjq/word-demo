"""Case studies are paraphrases of public examples. Only structural moves enter a project."""
from collections import Counter
import re
from atlas import library8

# Source, scope and lesson are visible to the reviewer, not copied into a project.
CASES=[
('channel','航道建设','朝天门至涪陵航道整治 · 总论','https://www.mee.gov.cn/ywgz/hjyxpj/jsxmhjyxpj/xmslqk/202002/W020200228368466145587.pdf#page=13',
 '国家规划提出区域发展要求。受水位变化影响，部分时段发生通航困难。因此需要明确整治对象。'),
('industry','改扩建','天津恒福赛喷涂生产线扩建 · 前言','https://www.tjdl.gov.cn/gongkai/zfxxgkzl/zfgbm/dlqzwfwb/gknr/xzxkfwsx/202501/W020250124510740661845.pdf#page=9',
 '现有厂房和生产线构成基准。新增工序改变产能和生产安排。依据用料种类和数量判别评价要求。'),
('road','敏感受体','荣昌区环线高速 · 噪声治理','https://sthjj.cq.gov.cn/zwgk_249/zfxxgkzl/fdzdgknr/hjyxpj/pzgcxx/sljsxmhpxxgg/202105/P020220421537164387992.pdf#page=192',
 '预测结果按年份区分。受地形高差和通风要求制约，比选不同降噪方式。采取分期治理措施。后续跟踪监测。'),
('solar','预测验证','灌东盐场配套升压站 · 电磁专题','https://jsychb.yancheng.gov.cn/module/download/downfile.jsp?classid=0&filename=36611d6ac99a48eea4b768e6ed8047ed.pdf#page=79',
 '依据评价等级选择方法。对比设备布置和运行工况。判断可比性后开展影响预测。'),
('reservoir','实施条件','玉龙水库 · 批复的验收要求','https://www.mee.gov.cn/xxgk2018/xxgk/xxgk11/202501/t20250108_1100239.html',
 '针对调度对生态过程的影响，采取流量保障措施。在线监测并列入蓄水前验收。'),
('channel','实施条件','南槽航道治理二期 · 批复的生态要求','https://www.mee.gov.cn/xxgk2018/xxgk/xxgk11/202506/t20250609_1120976.html',
 '保护对象的敏感期制约施工时段。调整不同工序安排。采取避让及进度控制措施。')]
MOVES=[
 ('政策目标','政策|规划|依据|导则|批复|标准'),('现状基准','现有|现状|基准|调查|先期'),
 ('现实制约','困难|制约|不满足|限制|不足|受.+影响'),('工程变化','新增|整治对象|调整|取消|扩建'),
 ('方案取舍','比选|选取|推荐|优于'),('比较前提','对比|可比性|比较|区别'),
 ('预测结果','预测|计算结果|验证结果'),('作用过程','导致|造成|对.+影响|从而'),
 ('保护措施','采取|治理|措施|避让|防治'),('跟踪验证','监测|验收|复测|考核')]
ROUTES={
 '建设取舍':'规划或需求落到具体建设任务，比较原方案与本期方案，解释制约、调整原因和剩余影响。',
 '改扩建':'从既有生产条件和新增需求起笔，区分现有、增量和扩建后合计，核算依托能力。',
 '影响路径':'从活动和工况写到传播过程及暴露对象，比较不同情景的控制因素。',
 '现状比较':'按调查范围和可比条件建立基准，解释差异是否足以改变评价重点。',
 '处置安排':'指出控制对象和触发条件，安排措施、验证方法与不满足时的处置。',
 '技术判据':'交代依据、适用时点和限制条件，再核对本项目证据，不能从文件标题推导合规。'}

def moves(parts):
    """Learn ordered rhetorical roles without retaining or passing on sentences."""
    counts=Counter()
    examples=[]
    for section,text in parts:
        seq=[]
        for s in re.split('[。！？\n]',text):
            matches=sorted((m.start(),name)for name,pat in MOVES if (m:=re.search(pat,s)))
            for _,name in matches:
                if not seq or seq[-1]!=name:seq.append(name)
        if len(seq)>1:
            counts.update(zip(seq,seq[1:]))
            examples.append((section,seq))
    return counts,examples

def public():
    result=[]
    for profile,task,name,url,text in CASES:
        _,items=moves([(task,text)])
        result.append(dict(profile=profile,task=task,name=name,url=url,body=text,steps=items[0][1]))
    return result

def patterns(book):
    with library8.connection() as db:
        rows=db.execute('SELECT section,body FROM blocks WHERE book=? ORDER BY CAST(seq AS INTEGER)',(book['id'],))
        counts,items=moves(rows)
    return [dict(left=a,right=b,count=n) for (a,b),n in counts.most_common(10)]

def snapshot(p):
    from eleven.shelf import references
    from fourteen.changes import accepted
    def normalize(s):return re.sub(r'[^一-龥a-z0-9]','',s.lower())
    from ten.knowledge import eligible
    ids=eligible(p)
    topics={p['profile'],*p['related']}
    project=normalize(p['name'])
    imported=[]
    for doc in references():
        if doc['id'] not in ids or doc['industry'] not in topics or doc['role']=='guide':continue
        name=normalize(doc['name'])
        if project in name or name in project:continue
        with library8.connection() as db:
            start=''.join(a[0] for a in db.execute('SELECT body FROM blocks WHERE book=? LIMIT 20',(doc['id'],)))
        if project in normalize(start):continue
        pairs=patterns(doc)
        if pairs:imported.append(dict(id=doc['id'],pairs=pairs))
    return dict(cases=[c for c in public() if c['profile'] in topics],learned=imported,experience=accepted(p))

def guidance(library,route):
    transitions=Counter()
    for doc in library['learned']:
        for x in doc['pairs']:transitions[x['left'],x['right']]+=x['count']
    for case in library['cases']:transitions.update(zip(case['steps'],case['steps'][1:]))
    order={'建设取舍':['政策目标','现实制约','工程变化','方案取舍'],'处置安排':['保护措施','跟踪验证'],
           '现状比较':['现状基准','比较前提'],'影响路径':['预测结果','作用过程'],'技术判据':['政策目标'],
           '改扩建':['现状基准','工程变化']}
    selected=[a+'后接'+b for (a,b),count in transitions.most_common() if a in order[route] or b in order[route]][:2]
    return ROUTES[route]+(' 可参考的行文衔接：'+'，'.join(selected) if selected else '')
