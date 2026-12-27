"""Project-independent invariants for the evidence and revision workflow."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from atlas import library8
from studio.store import read,save
from eleven.relations import graph,assign,pair
from eleven.chains import paths,supports
from eleven.contrast import tests
from eleven.strategy import leads
from eleven.repair import refill,verify,gaps
from eleven.shelf import browse,tag,references
from eleven.validation import validate
from ten.references import locate,annotated
from ten.knowledge import eligible
from ten.review import build
from test_ten import table,case

def plan():
    p=case('中心区改建公路工程',
        table('沿线保护目标',[['点位','用途'],['松柏小学','教学']]),
        table('声环境现状监测',[['名称','夜间现状值'],['松柏小学','40']]),
        table('监测计划',[['点位','频次'],['松柏小学','每季']]))
    p.update(edition=11)
    return p

class Links(TestCase):
    def test_coordinates_and_reuse(self):
        p=plan()
        edges=graph(p)
        for e in edges:
            for z in e['ends']:
                self.assertEqual(p['items'][int(z['k'])-1]['grid'][z['row']-1][z['col']-1],e['object'])
        chosen=assign(p,edges)
        self.assertTrue(chosen)
        self.assertEqual(len({pair(x)for x in chosen.values()}),len(chosen))

    def test_three_chapters(self):
        p=plan()
        idx={x['id']:x for x in p['items']}
        chain,=paths(graph(p),idx)
        self.assertFalse(supports('松柏小学。',chain,idx))
        self.assertTrue(supports('松柏小学教学期间和夜间现状值不对应，宜每季核对。',chain,idx))
        node=dict(code='4.1',title=chain['object'],level=2,ids=list(idx),assets=list(idx),body=['松柏小学。'],route=chain['ends'])
        r=dict(nodes=[dict(code='4',level=1,body=['正文'],assets=[],ids=[]),node],quality={},repairs=[],groups=[],chains=[],stats={})
        locate(p,r)
        validate(p,r)
        self.assertEqual(r['quality']['chains'],1)
        self.assertIn('参见',annotated(node)[0])
        node['route'][0]['row']=1
        self.assertRaises(ValueError,validate,p,r)

    def test_no_title_or_same_chapter_join(self):
        p=plan()
        for item in p['items']:item['chapter']=1
        self.assertEqual(graph(p),[])
        for i,item in enumerate(p['items']):
            item['chapter']=i+1
            item['title']='保护目标监测'
            item['grid'][1][0]='施工期'
        self.assertFalse(graph(p))

    def test_draft_is_not_source(self):
        p=plan()
        rows=leads(p['items'][1],['松柏小学为1530。'],'',200)
        self.assertTrue(rows)
        self.assertIn('40',rows[0])
        self.assertNotIn('1530',rows[0])

class Calculations(TestCase):
    def test_difference_base_and_monthly_rounding(self):
        from eleven.paired import differences,scope_issue
        grid=[['月份',*map(str,range(1,13)),'年均'],['天然水温',*['20.4']*13],
              ['下泄水温',*['15.1']*13],['天然水温-下泄水温',*['5.2']*13],
              ['取水水温',*['15.4']*13],['天然水温-取水水温',*['5.0']*13]]
        x=dict(kind='table',title='月水温（℃）',grid=grid)
        monthly,annual=differences(x)
        self.assertIn('得5.3',monthly['text'])
        self.assertIn('0.3℃',annual['text'])
        self.assertTrue(scope_issue('6月温差5.2℃。',[x]))
        self.assertFalse(scope_issue('6月温差5.3℃。',[x]))
        self.assertFalse(differences(dict(x,grid=grid+[[]])))

    def test_investment_layers_and_unit(self):
        from eleven.subtotals import price_checks
        x=dict(grid=[['项目','数量','单价（万元）','合价'],['','','','(万元)'],
                     ['设施','2','5','10'],['其他','1','2','3'],
                     ['分部合计','','','13'],['预备费','','','1.3'],['总投资','','','14.3']])
        detail,total=price_checks(x)
        self.assertEqual(detail['rows'],[3,4])
        self.assertIn('1行存在差异',detail['text'])
        self.assertIn('14.3万元，与末行合计一致',total['text'])
        x['grid'][1][-1]='(元)'
        self.assertFalse(price_checks(x))
    def test_reconcile_unit_and_balance(self):
        from eleven.subtotals import reconcile_rates
        a=dict(grid=[['设备','排气量(m3/h)','出口浓度(mg/m³)','排放速率(kg/h)'],['甲','500','10','0.005']])
        self.assertIn('相符',reconcile_rates(a)[0]['text'])
        a['grid'][1][-1]='5'
        self.assertIn('不一致',reconcile_rates(a)[0]['text'])
        a['grid'][0][-1]='排放速率(g/h)'
        self.assertEqual(reconcile_rates(a),[])
        b=dict(grid=[['来源','水量(m³/d)','拟回用量(m³/d)','拟外排量(m³/d)'],['甲','4','1','3'],['乙','1','0','1']])
        self.assertIn('拟外排4m³/d',reconcile_rates(b)[0]['text'])
        b['grid'][2][2]=''
        self.assertEqual(reconcile_rates(b),[])
    def test_compare_only_concurrent_equipment(self):
        from eleven.sequence import transitions
        x=dict(kind='table',merges=[[1,2,1,3]],grid=[
            ['时刻','状态','设备','功率(kW)','流量(m³/h)'],
            ['10min','开','甲泵','12','30'],['','开','乙泵','14','25'],['15min','停','甲泵','0','0']])
        result,=transitions(x)
        self.assertEqual(result['rows'],[2,3])
        self.assertIn('排序相反',result['text'])
        x['grid'][2][1]='停'
        self.assertFalse(transitions(x))

    def test_merged_classification_and_blank(self):
        from eleven.subtotals import check_groups
        x=dict(merges=[[3,1,4,1]],grid=[
            ['月份','设备总数','类型',''],['','','甲','乙'],['南区','','',''],
            ['五月','12','8','4'],['六月','7','5','3'],['七月','8','8','']])
        result,=check_groups(x)
        self.assertEqual(result['rows'],[4,5,6])
        self.assertIn('南区、六月的分项和为8，总数栏列为7',result['text'])
        self.assertIn('1行分项不全',result['text'])
        x['grid'][1][3]='其中乙类'
        self.assertEqual(check_groups(x),[])

    def test_time_is_not_duration(self):
        from eleven.sequence import DURATION,transitions
        x=table('时序',[['时刻','设备','功率','温度'],['10min','开','300','35'],['20min','停','0','42']])
        self.assertIn('升至42',transitions(x)[0]['text'])
        self.assertTrue(DURATION.search('停机20min后降温。'))
        self.assertFalse(DURATION.search('20min记录时设备状态为停。'))
        x['grid'][0][0]='停机后时间'
        self.assertEqual(transitions(x),[])
    def test_scale_ambiguity(self):
        from eleven.repair import check_scale
        self.assertEqual(check_scale(table('数量',[['样点','数量（106个）']]))[0]['columns'],[2])
        self.assertFalse(check_scale(table('数量',[['样点','数量（10⁶个）']])))
    def test_residual(self):
        x=table('校准',[['站名','高度','同左','实测值-计算值'],['站名','实测值','计算值','差值'],['甲','1','2','-1'],['乙','2','1','1'],['丙','1','1','0']])
        self.assertIn('0.66667',tests(x)[0]['text'])
        x['grid'][3][-1]='90'
        self.assertIn('隔离',tests(x)[0]['method'])
        self.assertEqual(tests(x)[0]['rows'],[4])
    def test_no_extrapolation(self):
        x=table('产量',[['年份','产量'],['2014','10'],['2015','20'],['2016','15']])
        self.assertIn('2015年',tests(x)[0]['text'])
        x['grid'][2][-1]=''
        self.assertFalse(tests(x))
    def test_pairing(self):
        x=table('流量',[['路段','情景','总量'],['甲','有工程','15'],['甲','无工程','12'],['乙','有工程','17'],['乙','无工程','20'],['丙','有工程','18']])
        self.assertIn('相反',tests(x)[0]['text'])
        self.assertEqual(tests(x)[0]['rows'],[2,3,4,5])
        x['grid'][2][2]=''
        self.assertFalse(tests(x))

class Supplement(TestCase):
    def test_split_overlong_batch_without_dropping_input(self):
        from eleven.repair import request_batch
        seen=[]
        def submit(folder,key,prompt,fields,limit,stage):
            seen.append(prompt)
            if len(fields)>1:raise ValueError("27B 复核结果不完整 (100, 2100, 'length')")
            return {fields[0]:prompt}
        with TemporaryDirectory() as d, patch('eleven.repair.invoke',submit):
            run=lambda:request_batch(Path(d),'检查\n甲原表\n\n乙原表',['a','b'],['甲原表','乙原表'])
            first=run()
            self.assertEqual(first,{'a':'检查\n甲原表','b':'检查\n乙原表'})
            self.assertEqual(first,run())
            self.assertEqual(seen.count('检查\n甲原表\n\n乙原表'),1)
    def test_do_not_retry_unrelated_error(self):
        from eleven.repair import request_batch
        with TemporaryDirectory() as d, patch('eleven.repair.invoke',side_effect=ValueError('未找到服务')) as submit:
            with self.assertRaisesRegex(ValueError,'未找到服务'):
                request_batch(Path(d),'甲\n\n乙',['a','b'],['甲','乙'])
            submit.assert_called_once()

    def setUp(self):
        self.idx={'1':plan()['items'][0]}
        self.group=dict(code='1.1',title='对象',ids=['1'],units={'1':['松柏小学用于教学。']},
                        parts=dict(synthesis=['松柏小学。'],effect=['涉及教学活动影响。'],action=['核查作息时间。']))
        self.r=dict(veto=[],stats={'1':[]},groups=[self.group])
    def test_no_length_gate(self):
        self.group['units']['1']=['需核对松柏小学影响范围。']
        self.assertFalse(gaps(self.group,'1',self.idx,[],[]))
        self.group['units']['1']=['松柏小学。'*90]
        self.assertTrue(gaps(self.group,'1',self.idx,[],[]))
    def test_refill(self):
        proposal='松柏小学的教学时段仍需结合实际作息核实。'
        with TemporaryDirectory() as t,patch('eleven.repair.invoke',return_value={'item0':proposal}),patch('eleven.repair.examine',return_value={}),patch('eleven.repair.progress'):
            refill(Path(t),dict(name='任意工程'),self.r,self.idx)
            self.assertEqual(self.group['units']['1'][-1],proposal)
            self.assertTrue(self.r['repairs'][0]['accepted'])
    def test_veto_supplement(self):
        with TemporaryDirectory() as t,patch('eleven.repair.invoke',return_value={'item0':'教学活动需核实。'}),patch('eleven.repair.examine',return_value={'1':'证据不足'}),patch('eleven.repair.progress'):
            refill(Path(t),dict(name='任意工程'),self.r,self.idx)
            self.assertFalse(self.r['repairs'][0]['accepted'])
            self.assertEqual(len(self.group['units']['1']),1)
    def test_unknown_number(self):
        out,cuts=verify('预计达到383分贝。',(self.group,'1','','20',['1']),self.idx,set(),[])
        self.assertFalse(out)
        self.assertTrue(cuts)

class Editing(TestCase):
    def test_quantity_does_not_establish_probability(self):
        from eleven.editing import proofread
        node=dict(code='1',proof=False,body=['因设备数量更多，事故发生概率更高。需核对运行时间。'])
        r=dict(nodes=[node],veto=[],repairs=[])
        proofread(r)
        self.assertEqual(node['body'],['需核对运行时间。'])
    def test_unverified_outfall(self):
        from eleven.editing import proofread
        node=dict(code='1',proof=False,body=['若回用中断，外排量将增至20立方米。应核对调蓄容量。'])
        r=dict(nodes=[node],veto=[],repairs=[])
        proofread(r)
        self.assertEqual(node['body'],['应核对调蓄容量。'])
    def test_unstated_configuration(self):
        from eleven.editing import unsupported_design
        self.assertTrue(unsupported_design('横断面设双向六车道。','路基宽度30m'))
        self.assertTrue(unsupported_design('扩容后即可满足设计要求。','扩容工程'))
        self.assertFalse(unsupported_design('拟设双回路。','双回路输电工程'))
        self.assertFalse(unsupported_design('需确认是否设置应急车道。','道路改建'))
    def test_independent_change_directions(self):
        from eleven.editing import direction_issue
        self.assertTrue(direction_issue('设施从1处、35米减至2处、21米。'))
        self.assertFalse(direction_issue('设施从3处、35米减至2处、21米。'))
    def test_remove_prompt_and_audit_changes(self):
        from eleven.editing import proofread
        line='二者不能互代：实测浓度为0.8mg/L，预测值仅用于方案比较。'
        node=dict(code='2',proof=False,body=[line,'5分属较低风险等级，M值反映工艺复杂度。'])
        raw=dict(code='3',proof=True,body=[line])
        r=dict(nodes=[node,raw],veto=[],repairs=[dict(accepted=True,body=line)])
        proofread(r)
        self.assertEqual(node['body'][0],'实测浓度为0.8mg/L，预测值仅用于方案比较。')
        self.assertEqual(r['repairs'][0]['body'],node['body'][0])
        self.assertEqual(raw['body'],[line])
        self.assertEqual(r['copyedits'][0]['before'],line)
    def test_dont_infer_risk_grade(self):
        from eleven.editing import proofread
        node=dict(code='3',proof=False,body=['M值为5分属较低风险等级。需核实工艺参数。'])
        r=dict(nodes=[node],veto=[],repairs=[])
        proofread(r)
        self.assertEqual(node['body'],['需核实工艺参数。'])
        self.assertEqual(len(r['veto']),1)

class Library(TestCase):
    def setUp(self):
        temp=TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.base=Path(temp.name)
        for k,v in [('eleven.shelf.ROOT',self.base),('atlas.library8.DB',self.base/'tmp.db')]:
            m=patch(k,v);m.start();self.addCleanup(m.stop)
        self.f=self.base/'a';self.f.mkdir()
        self.p=plan()
        save(self.f,'project',self.p)
    def test_search_and_scope(self):
        self.assertEqual(browse(dict(q='松柏小学 40'))['total'],1)
        self.assertFalse(browse(dict(q='松柏小学',scope='books'))['rows'])
        self.assertFalse(browse(dict(industry='solar'))['docs'])
        self.assertFalse(browse(dict(kind='report'))['total'])
        save(self.f,'output',dict(nodes=[dict(code='1',title='说明',body=['松柏小学。'])]))
        self.assertEqual(browse(dict(kind='report',q='松柏'))['total'],1)
    def test_book_categories_and_leakage(self):
        b=library8.ingest('参考.txt','一般方法。'.encode())
        tag(b['id'],'road')
        self.assertEqual(references()[0]['industry'],'road')
        self.assertIn(b['id'],eligible(self.p))
        own=library8.ingest('同名.txt',self.p['name'].encode())
        tag(own['id'],'road')
        self.assertNotIn(own['id'],eligible(self.p))
        self.assertRaises(ValueError,tag,b['id'],'notanindustry')
