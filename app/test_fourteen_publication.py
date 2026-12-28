import unittest
from unittest.mock import patch
from decimal import Decimal as D
from fourteen.corrections import apply,monthly,price_refs,cost_correction,correction
from fourteen.proofs import derive
from fourteen.runtime import PHASES,TOOLS
from fourteen.changes import reuse

class Publication(unittest.TestCase):
    def test_distance_origin(self):
        from fourteen.conditions import reference_distance
        registry=[('甲村','40','设施围墙')]
        text='甲村距源40米，工频电场强度为5V/m。'
        self.assertIn('距设施围墙40米',reference_distance(text,'现状',registry)[1])
        for line in (text.replace('甲村','乙村'),text.replace('40','400')):
            self.assertIsNone(reference_distance(line,'现状',registry))

    def test_construction_schedule(self):
        from fourteen.conditions import causation
        text='设备数量导致工序持续时间不同。'
        self.assertIn('班组数量',causation(text,'建设规模')[1])
        self.assertIsNone(causation(text,'施工进度'))
        self.assertIsNone(causation('若'+text,'建设规模'))

    def test_background_not_project_effect(self):
        from fourteen.conditions import causation
        why,text,refs=causation('甲点距厂界50米，处于近场，导致其工频电场强度达2V/m。','工频现状')
        self.assertIn('2V/m',text)
        self.assertIn('现状',text)
        self.assertNotIn('导致',text)

    def test_occupancy_is_not_a_prompt(self):
        from twelve.review import DRAFT
        self.assertIsNone(DRAFT.search('作为值守场所，人员暴露时长仍须核实。'))
        self.assertTrue(DRAFT.search('作为专业人员，请补充内容。'))

    def test_partial_plan(self):
        from fourteen.consistency import summary_context
        grid=[['点位','因子'],['甲村','噪声'],['乙村','噪声']]
        p=dict(items=[dict(id='9',kind='table',title='监测计划',grid=grid,merges=[])])
        line='监测计划仅针对甲村，缺乏对乙村的对应监测安排。'
        self.assertNotIn('缺乏',summary_context(p,line))
        self.assertIn('乙村',summary_context(p,line))
        self.assertIn('若'+line,summary_context(p,'若'+line))
        self.assertIn('缺乏',summary_context(p,line.replace('乙村','丙村')))
        self.assertEqual(self.doc(grid,[line],'监测计划')['nodes'][0]['body'],['监测计划列有乙村，监测因子为噪声。'])

    def doc(self,grid,body,title='',merges=None):
        p=dict(brief='',items=[dict(id='2',title=title,kind='table',grid=grid,merges=merges or [])])
        r=dict(arbitrations=[],audits=[],stats={},veto=[],
               nodes=[dict(code='1',ids=['2'],body=body,proof=False)])
        apply(p,r)
        copy=str(r)
        apply(p,r)
        self.assertEqual(copy,str(r))
        return r

    def test_direction(self):
        r=self.doc([['对象','旧值','新值'],['甲','0.12','0.92']],['甲由0.12降至0.92。'])
        self.assertEqual(r['nodes'][0]['body'],['甲由0.12升至0.92。'])
        self.assertEqual(r['arbitrations'][0]['evidence'][0]['rows'],[2])

    def test_orientation_and_explanation(self):
        r=self.doc([['保护目标','可能性','敏感程度'],['乙区供水厂','工程位于取水口上游。','甲']],
            ['乙区供水厂位于工程上游。应重点调查逆流风险。还要核查水质。'])
        s=r['nodes'][0]['body'][0]
        self.assertIn('位于取水口上游',s)
        self.assertNotIn('逆流',s)
        self.assertTrue(s.endswith('还要核查水质。'))

    def test_annual_scope(self):
        data=[['月份',*map(str,range(1,13)),'年均'],['实测量','1']+['2']*11+['0'],['同期值','1']+['3']*11+['1']]
        table=(dict(title='某年数据',id='n'),data)
        ans=monthly('实测量在1至3月高于同期值。',table)
        self.assertIn('1月等于同期值',ans[1])
        self.assertNotIn('高于',ans[1])
        self.assertIsNone(monthly('实测量在3至8月低于同期值。',table))
        data[2][3]=''
        self.assertIsNone(monthly('实测量在3至8月高于同期值。',table))

    def test_combined_cost(self):
        r=self.doc([['对象','投资'],['甲','100'],['乙','']],['费用各100万元。'],merges=[[2,2,2,3]])
        self.assertIn('合并栏',r['nodes'][0]['body'][0])

    def test_switch_conditions(self):
        p=dict(items=[dict(kind='table',id='a',title='记录',merges=[],
            grid=[['时刻','开关','最大浓度','面积'],['时','状态','值','值'],['1h','开','210','50'],['3h','停','110','—']])])
        s=next(derive(p))
        self.assertIn('降低100',s['text'])
        self.assertIn('不能据此填写为零',s['text'])

    def test_totals(self):
        data=[['区域','分区（km）','',''],['区域','全长','调整长度','比例（%）'],
              ['甲','2','1','50'],['分区小计','4','2','50'],['全线总计','8','2','25']]
        p=dict(items=[dict(kind='table',id='a',title='范围',grid=data,merges=[])])
        self.assertIn('分母',next(derive(p))['text'])
        data[-1][1]='0'
        self.assertFalse(list(derive(p)))

    def test_cost_attribution(self):
        grid=[['项','数量','单价','金额'],['甲','2','3','7']]
        tables={'a':(dict(title='投资表甲'),grid)}
        stats={'a':[dict(method='数量乘同币种单价，逐行对照金额',rows=[2],columns=[2,3,4],text='第2行不合')]}
        found=price_refs(tables,stats)
        item=cost_correction('需核实异表中第2行单价3与金额7。',found,tables)
        self.assertIn('投资表甲',item[1])
        self.assertIsNone(cost_correction('需核实异表中第2行单价1与金额2。',found,tables))

    def test_source_and_receptor(self):
        from fourteen.conditions import assess
        sites={'甲学院':('西北','教学',dict(k='1'))}
        corrected=assess('西北风时甲学院为下风向。',sites,[])
        self.assertIn('向东南',corrected[1])
        self.assertIsNone(assess('东南风时甲学院为下风向。',sites,[]))
        self.assertIn('受体',assess('甲学院因距离近，构成主要风险源。',sites,[])[1])

    def test_conditional_estimates(self):
        from fourteen.conditions import assess
        t='残渣平均每次转运量约3吨，若超过额定值需调整计划。'
        check=assess(t,{},[('残渣',dict(k='3'))])
        self.assertIn('库存无净变化',check[1])
        self.assertFalse(assess(check[1],{},[('残渣',dict(k='3'))]))

    def test_design_and_threshold(self):
        from fourteen.assumptions import qualify
        rows=[('甲站','dB',D('54'),dict(k='a'))]
        line='甲站若夜间超过54dB，调整设备。'
        self.assertIn('预测值',qualify(line,'',(rows,''))[1])
        self.assertFalse(qualify(line,'',(rows,'现场标准54dB')))
        self.assertFalse(qualify(line,'',([],'')))

    def test_permissions(self):
        self.assertEqual(len(TOOLS),8)
        self.assertEqual(len(PHASES),5)
        self.assertCountEqual([v for tools in TOOLS.values()for v in tools],[v for stage in PHASES.values()for v in stage])

    def test_policy_revision(self):
        plan={'n':dict(ids=['1'],depends=[])}
        research=dict(sources=[dict(id='source',sha='before')],cutoff='2024-01-01',matches={'n':[]})
        old=dict(groups=[dict(code='n',ids=['1'],title='test')],nodes=[],research=research,audits=[])
        now=dict(research=dict(research,sources=[dict(id='source',sha='after')]),analysis=dict(mandates=plan))
        with patch('fourteen.changes.parent',return_value=old):
            self.assertEqual(reuse(dict(plan=old['groups'],branch=dict(change=dict(k='2'),affected=[])),now),{})
        self.assertEqual(now['history'][0]['affected'],['n'])
