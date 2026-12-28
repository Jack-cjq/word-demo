"""Small invented cases for V13. No customer material, inference, or network calls."""
from unittest import TestCase
from pathlib import Path
from tempfile import TemporaryDirectory
from thirteen.compute import plans,rates,periods,seasonal,simultaneous,distribution
from thirteen.semantic import describe,select
from thirteen.methods import search
from thirteen.plan import budget
from thirteen.audit import findings,omissions,screen
from twelve.inputs import prepare
from twelve.flow import execute
from studio.intake import archive,collect
from ten.planning import configure

class Publication(TestCase):
    def test_forecast_interval(self):
        from thirteen.timecheck import windows
        rows=[['区域','时间轨迹','影响情况'],['西侧','1h30min','抵达甲地'],['西侧','2h','到达乙地'],
              ['西侧','≥3h','到达丙地'],['东侧','1h','到达丁地']]
        a,=windows(rows)
        self.assertIn('相隔30分钟',a['text'])
        self.assertEqual([2,3],a['rows'])

    def test_all_tied_times(self):
        from thirteen.timecheck import tied_peaks
        rows=[['时刻','最大浓度','范围'],['时刻','最大浓度','面积'],['1h','27','8'],['2h','27','11'],['3h','18','11']]
        items=[dict(method='按作业对象定位浓度与面积峰值',text='两项指标。',rows=[3,4,5])]
        tied_peaks(rows,items)
        self.assertIn('1h、2h',items[0]['text'])
        self.assertIn('2h、3h',items[0]['text'])

    def test_scope(self):
        from thirteen.scope import scopes,check_panel
        rows=[['地区','年份','水量','同左'],['地区','年份','计划','实际'],['东区','2018年','1','2'],
              ['东区','2019年','2','4'],['西区','2018年','2','1'],['西区','2019年','6','8']]
        x=table('水量',rows)
        items=list(scopes(rows))
        n=dict(ids=['1'],level=3,code='1.1.1',body=['东区水量在1～6。西区水量在2～6。'])
        log=[]
        check_panel(n,{'1':x},{'1':items},log)
        self.assertEqual(n['body'],['西区水量在2～6。'])
        self.assertEqual(len(log),1)

    def test_monitoring_schedule(self):
        from thirteen.scope import scopes
        fact,=scopes([['区域','名称','监测频次'],['甲','北站','每年2次'],['乙','西站','每月1次']])
        self.assertIn('北站为每年2次',fact['text'])
        self.assertIn('西站为每月1次',fact['text'])

    def test_direction_with_intervening_date(self):
        from thirteen.trim import limit_claim
        self.assertTrue(limit_claim('后期均值2.03 mg/L略高于2-4月的3.17 mg/L。'))
        self.assertFalse(limit_claim('后期均值2.03 mg/L低于2-4月的3.17 mg/L。'))
        self.assertFalse(limit_claim('预测值2.03 mg/L高于1月的3.17 µg/L。'))
        self.assertFalse(limit_claim('区间1至2米低于1至3米。'))

    def test_season_columns(self):
        from thirteen.contrasts import season_columns
        rows=[['样点','丰度','同左'],['样点','3月','6月'],['甲','3','6'],['乙','5','4'],['丙','4','4'],['平均','4','5']]
        a,=season_columns(rows)
        self.assertEqual(a['rows'],[3,4,5,6])
        self.assertIn('列示均值分别为4和5',a['text'])
        self.assertIn('3个样点',a['text'])

    def test_aligned(self):
        from thirteen.contrasts import aligned
        rows=[['项目','时期','甲站','乙站'],['流量','2000年','15','16'],['流量','2004年','17','13']]
        a,=aligned(rows)
        self.assertIn('方向相反',a['text'])
        self.assertIn('差额-3',a['text'])

    def test_no_double_count(self):
        from thirteen.contrasts import totals
        rows=[['区域','项目','面积'],['东','工程一','12'],['东','小计','12'],['西','工程二','9'],['西','小计','9'],['合计','','21']]
        a,=totals(rows)
        self.assertEqual(a['rows'],[3,5,6])
        rows[-1][-1]='42'
        self.assertEqual(list(totals(rows)),[])

    def test_distinct_caveats(self):
        from thirteen.trim import duplicated
        proof=['东岸临时用地区共计8处，全部位于界内。']
        self.assertTrue(duplicated(proof[0],proof))
        self.assertFalse(duplicated('东岸临时用地区共计8处，但仍应核查是否位于界内。',proof))

def table(title,rows):
    return dict(id='1',kind='table',title=title,grid=rows,merges=[])

class Calculations(TestCase):
    def test_opposite(self):
        data=[['项目','甲方案','同左','乙方案','同左'],
              ['项目','处','公顷','处','公顷'],['西区','同左','同左','同左','同左'],
              ['料场','2','12.4','3','8.2'],['空白','','','1','3']]
        v,=plans(data)
        self.assertEqual(v['rows'],[4])
        self.assertIn('反向',v['method'])
        self.assertIn('西区料场',v['text'])
        self.assertIn('减少4.2公顷',v['text'])
        data[1][4]='亩'
        self.assertEqual(list(plans(data)),[])

    def test_uneven(self):
        rows=[['年度','产量（吨）'],['2010','5'],['2012','6'],['2017','10']]
        r,=rates(rows)
        self.assertIn('0.5',r['text'])
        self.assertIn('0.8',r['text'])
        self.assertEqual(list(rates(rows+[rows[1]])),[])

    def test_series(self):
        rows=[['站点','设计最低水位（m）','施工水位（m）'],['甲','2.1','3'],['乙','2.2','3.1']]
        self.assertIn('0.9米',next(simultaneous(rows))['text'])
        rows[1][1]=''
        self.assertEqual(list(simultaneous(rows)),[])

    def test_batches(self):
        rows=[['监测一','同左','同左'],['点位','昼间','夜间'],['甲','45','36'],
              ['监测二','同左','同左'],['乙','昼间','夜间'],['','50','38']]
        rows[-1][0]='同左'
        a,b=periods(rows)
        self.assertNotIn('监测一',b['text'])
        self.assertIn('监测二，乙',b['text'])

    def test_aggregate(self):
        rows=[['点位','年月','合计'],['甲','1月','9'],['甲','5月','8'],['乙','1月','3'],['乙','5月','12'],['合计','5月','20']]
        t,=seasonal(rows)
        self.assertEqual(t['rows'],[2,3,4,5])
        self.assertIn('方向不同',t['text'])

    def test_second_header(self):
        x=table('观测分布',[['断面','指标（m）','同左'],['断面','1','2'],['甲','3','4']])
        self.assertEqual(list(distribution(x['grid'],describe(x))),[])

class Plan(TestCase):
    def test_semantics(self):
        x=table('河口扩散面积',[['点位','面积（km²）'],['西岸','33'],['东岸','20']])
        t=describe(x)
        self.assertEqual(t['columns'][1]['unit'],'km²')
        self.assertEqual(t['columns'][0]['role'],'受体')
        self.assertEqual(search('port',dict(ids=['1'],topic='扩散'),{'1':t})[0]['domain'],'扩散')

    def test_select_boundary(self):
        x=table('设备监测',[['点位','浓度（mg/L）']]+[['南段',str(i)]for i in range(45)])
        lines,keep=select(x,[],'',85,describe(x))
        self.assertTrue({1,2,46}<=set(keep))
        self.assertLessEqual(sum(len(t)+1 for t in lines.splitlines()[1:]),85)

    def test_counterexample_first(self):
        x=table('方案对照',[['点位','工程量'],['东区','23'],['西区','86']])
        b=budget(dict(ids=['1']),{'1':describe(x)},{'1':[dict(method='反向变化')]},{'1':x})
        self.assertIn('反例',b['1']['granted'])
        self.assertLessEqual(b['1']['chars'],330)

    def test_omission(self):
        x=table('设备布置',[['点位','工程量'],['东区','23'],['西区','86']])
        job=dict(allocation={'1':dict(granted=['对象差异'],targets=['对象差异'])},deep=True)
        gaps=omissions(job,{'1':['东区有设备。']},['1'],{'1':x})
        self.assertTrue({'1','effect','action','challenge','synthesis'}<=gaps.keys())
        self.assertTrue(all(findings(dict(effect=['不同工序导致影响。'],action=['应复测并调整。'],challenge=['若发生变化。']),True,True).values()))

    def test_dubious_claim(self):
        parts={'1':['呈线性增长。','不能按线性增长外推。']}
        log=[]
        screen({},parts,{'1':[dict(method='非等距年度变化率')]},['1'],log,'3')
        self.assertEqual(parts['1'],['不能按线性增长外推。'])
        self.assertEqual(len(log),1)

    def test_old_files_rejected(self):
        with TemporaryDirectory() as tmp:
            f=Path(tmp)
            (f/'old-draft.txt').touch()
            with self.assertRaisesRegex(ValueError,'重新上传'):execute(f,dict(edition=13),True)

    def test_cross_industry(self):
        for key in ('road','solar','industry'):
            with self.subTest(key=key),TemporaryDirectory() as tmp:
                p=collect(Path(tmp),archive((Path(__file__).parent/'examples'/(key+'.zip')).read_bytes()))
                p['edition']=13
                configure(p,'auto')
                idx,stats,graph,*_=prepare(p)
                self.assertEqual(p['profile'],key)
                self.assertEqual(len(graph['types']),9)
                self.assertTrue(any(c['scope']==key for a in graph['plan'].values()for c in a['cards']))
                self.assertTrue(all('roles'in e and 'cautions'in e for e in graph['edges']))
                self.assertTrue(all(a['allocation'] for a in graph['plan'].values()))
