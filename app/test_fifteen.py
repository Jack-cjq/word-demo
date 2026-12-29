"""Regression checks without a model or external sources."""
from unittest import TestCase
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from fifteen.logic import moves,public,guidance
from fifteen.calculate import extend,minute,residual,loads
from fifteen.research import render,select,choose_method
from fifteen.author import challenge,adjudicate
from fifteen.review import separate,problem,settle
from eleven.shelf import browse,tag
from atlas.library8 import ingest

class DecisionTests(TestCase):
    def test_structural_learning(self):
        counts,_=moves([('前言','国家规划要求提升能力。现有厂区空间不足。拟新增涂装车间。')])
        self.assertTrue(counts['政策目标','现状基准'])
        text=guidance(dict(learned=[],cases=public()),'建设取舍')
        self.assertIn('后接',text)
        self.assertFalse(any(c['name'] in text for c in public()))

    def test_search_separation(self):
        with TemporaryDirectory()as tmp,patch('atlas.library8.DB',Path(tmp)/'s.db'):
            b=ingest('外部厂区.txt','现有厂房面积4820平方米。新增工序改变布局。'.encode())
            tag(b['id'],'industry','case')
            doc=browse(dict(scope='logic',industry='industry',q='工程变化',doc='v15-observed-'+b['id']))
            self.assertTrue(doc['rows'])
            self.assertNotIn('4820',str(doc))
            road=browse(dict(scope='examples',industry='road'))
            self.assertEqual({d['industry'] for d in road['docs']},{'road'})
            self.assertTrue(road['rows'])
            tag(b['id'],'industry','guide')
            self.assertNotIn(b['name'],str(browse(dict(scope='logic'))))

    def test_select_whole_facts(self):
        a=dict(subject='甲厂',k='x',row=3,col=2,tags=['变更'],text='本期取消备用机组。')
        b=dict(a,text='采取相应防护措施。',tags=['措施'])
        self.assertEqual(select([b,a,a],len(render(a))+1,{'甲厂':{'x'}}),[a])
        self.assertEqual(select([a],3,{'甲厂':{'x'}}),[])

    def test_precondition(self):
        job=dict(cards=[dict(ask='浓度峰值'),dict(ask='其他')])
        self.assertEqual(choose_method(job,dict(topic='扩散'),'','时间')['ask'],'其他')
        self.assertIn('响应窗口',choose_method(job,dict(topic='风险'),'时间轨迹及油膜','时间')['title'])

    def test_time_and_scope(self):
        self.assertEqual(minute('≥5h20min'),('≥',320))
        self.assertIsNone(minute('12'))
        x=dict(id='a',kind='table',merges=[],grid=[['位置','到达时间'],['甲村','≥5h20min']])
        stats={'a':[]}
        rows=extend({'a':x},stats)
        self.assertEqual(stats['a'][0]['rows'],[2])
        self.assertIn('不早于',stats['a'][0]['text'])
        self.assertTrue(problem('甲村到达时间为320分钟。',rows))
        self.assertFalse(problem('乙村到达时间为320分钟。',rows))
        self.assertFalse(problem('甲村到达时间不早于320分钟。',rows))
        line='甲村到达时间为5小时20分钟。'
        node=dict(ids=['a'],body=[line],code='1',proof=False)
        r=dict(analysis=dict(decision=dict(times=rows,nodes=[]),mandates={}),nodes=[node],arbitrations=[])
        settle(dict(outline=[{}]),r)
        self.assertEqual('甲村到达时间不早于5小时20分钟。',node['body'][0])
        node.update(edited=True,body=[line])
        settle(dict(outline=[{}]),r)
        self.assertEqual(node['body'],[line])

    def test_conditional_language(self):
        from fifteen.review import narrow
        row=dict(k='a',subject='下段',sign='≥',value='≥2h',minutes=120,rows=[3],columns=[1,2],
                 detail='到达东岸水厂附近水域。')
        s='先经西岸，2小时到达东岸水厂。'
        a,refs=narrow(s,[row])
        self.assertEqual(a,'先经西岸，不早于2小时到达东岸水厂。')
        self.assertEqual(narrow(a,[row]),(a,[]))
        self.assertEqual(narrow(s,[row,dict(row,sign='=')]),(s,[]))
        text='厂区拟在次年搬迁，无长期不利影响。'
        self.assertIn('落实前',narrow(text,[])[0])
        self.assertEqual(narrow('不能说环境影响为零。',[])[0],'不能说环境影响为零。')

    def test_residual_reproducible(self):
        a=[['断面','水位','水位','实测值-计算值（m）'],['','实测值','计算值','偏差']]
        a.extend([[k,'25.17','25.21','-0.04']for k in '甲乙丙'])
        self.assertIn('高于实测值',next(residual(a))['text'])
        a[-1][-1]='0.04'
        self.assertFalse(list(residual(a)))

    def test_loads_not_measured(self):
        a=[['区','装机容量（MW）','年等效小时（h）'],['甲','1.2','1050'],['乙','1','1060']]
        self.assertIn('2320',next(loads(a))['text'])
        self.assertNotIn('已发电',next(loads(a))['text'])
        self.assertFalse(list(loads(a+[a[-1]])))

    def test_claim_boundaries(self):
        self.assertEqual(separate('测值为6.8，符合GB要求。'),'测值为6.8。符合GB要求。')
        self.assertTrue(problem('本期取消建设，环境影响为零。',[]))
        self.assertFalse(problem('本期取消建设，仍应查明间接影响。',[]))

    def test_column_before_caption(self):
        from fifteen.validation import unit_cells,compare
        x=dict(id='x',kind='table',merges=[],title='年度计划（万尾）',grid=[
            ['名称','数量（万尾）','预算（万元）'],['甲','60','15'],['总计','','70']])
        cells=unit_cells(dict(items=[x]),{'x':dict(header=1)})
        claim=dict(code='1',ids=['x'],line='合计70万元。另有70万尾。',kind='文字判断')
        result=compare(cells,{'1/0':claim})
        self.assertEqual([v['measure'] for v in result['review']],['70万尾'])
        self.assertEqual(result['review'][0]['candidates'][0]['col'],3)

    def test_co_located_conditions(self):
        from fifteen.conditions import paired
        x=dict(k='3',subject='甲区',row=2,col=2,text='该地区现有库容无法满足全年贮存要求。',tags=['约束'])
        y=dict(x,col=3,text='扩容改建工程完成前不实施新增生产线。',tags=['变更'])
        self.assertFalse(list(paired([x,y])))
        x['text']='现有库容无法满足全年贮存要求。'
        self.assertEqual(len(list(paired([x,y]))),1)
        self.assertFalse(list(paired([x,dict(y,row=3)])))
        self.assertFalse(list(paired([x,dict(y,col=4)])))

    def test_repeated_direction(self):
        from fifteen.conditions import directions,check_locations
        rows=list(directions('b',[['工段','监测点位'],['北岸工区','上游50m，上游500m']]))
        n=dict(code='1',body=['监测点位在上下游50m至500m。','建议监测点位在上下游50m至500m。'])
        r=dict(arbitrations=[])
        check_locations(n,rows,r)
        self.assertIn('布点图',n['body'][0])
        self.assertIn('建议',n['body'][1])
        self.assertEqual(len(r['arbitrations']),1)

    def test_risk(self):
        m=dict(risk='常规',counter=['范围'],conditions=['口径'],pack=[])
        g=dict(code='1')
        r=dict(analysis=dict(mandates={'1':m}),audits=[dict(code='1',decision='待核',line='甲',why='查原件',status='待核')],arbitrations=[])
        with patch('fourteen.agents.independent')as ask,patch('fourteen.agents.adjudicate')as judge:
            challenge(None,{},g,r,{})
            ask.assert_not_called()
            adjudicate(None,{},g,r,{},None,None,None,{})
            judge.assert_not_called()
            self.assertEqual(r['arbitrations'][0]['result'],'待核')
            m['risk']='关键'
            challenge(None,{},g,r,{})
            ask.assert_called_once()
            r['audits'][0]['decision']='冲突'
            adjudicate(None,{},g,r,{},None,None,None,{})
            judge.assert_called_once()
