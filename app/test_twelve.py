"""Regression fixtures use invented names and quantities. No model or network is required."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from twelve.analysis import rank,balances,series
from twelve.patterns import peaks,ledger,measurements,scenarios
from twelve.review import decision,review,scrub,relation
from twelve.inputs import prepare,select
from twelve.flow import execute
from eleven.shelf import browse,tag
from atlas.library8 import ingest
from studio.store import read,save
from studio.intake import collect,archive
from ten.planning import configure

class Style(TestCase):
    def test_blank_schedule(self):
        from twelve.publication import blank_axis,qualify
        x=dict(id='a',kind='table',title='分段进度计划',merges=[],grid=[['工序','9','10','11','12'],['开挖','','','','']])
        r=dict(stats={'a':[]},nodes=[dict(code='1',proof=False,ids=['a'],assets=['a'],body=['进度表缺失月份。若并行开挖需核查。'])],veto=[])
        qualify(dict(items=[x],brief=''),r)
        self.assertIn('原进度图',r['nodes'][0]['body'][0])
        self.assertEqual(r['nodes'][0]['body'][1],'若并行开挖需核查。')
        self.assertEqual(len(r['veto']),1)
        self.assertFalse(blank_axis(dict(x,title='断面逐月监测')))
        x['grid'][1][-1]='●'
        self.assertFalse(blank_axis(x))

    def test_prompt_echo(self):
        flags=[]
        self.assertFalse(scrub('反向检验建设安排，聚焦技术条件。要求：无标题编号，撰写正式中文自然段。','',[],'',flags,'2',set()))
        self.assertIn('退回',flags[0]['reason'])

class EndToEnd(TestCase):
    def test_timing(self):
        from twelve.benchmark import breakdown
        req=dict(stage='取证',seconds=1.6,tokens=50,out=5,decode_ns=1000000000)
        self.assertEqual(breakdown([req,req,dict(stage='逐表分析',elapsed=1.8)]),
            {'取证':dict(calls=2,seconds=3.2,input=100,output=10,decode=2)})

    def test_draft_and_export(self):
        self.run_edition(12)

    def test_research_and_export(self):
        self.run_edition(13)

    def test_agents_and_export(self):
        self.run_edition(14)

    def test_v15(self):
        self.run_edition(15)

    def run_edition(self,edition):
        from io import BytesIO
        from docx import Document
        from studio.render import document
        from twelve.benchmark import measure,verify
        from atlas.inference import log
        sample=Path(__file__).parent/'examples'
        counter=0
        def model(f,data,stage):
            nonlocal counter
            log(f,stage=stage,seconds=.1,tokens=8,out=10)
            self.assertEqual(data['options']['num_ctx'],16384)
            answer={}
            for field in data['format']['required']:
                counter+=1
                answer[field]=chr(20000+counter)+'区若发生偏移，应核查位置变化对监测的影响。'
            if stage=='独立审查':answer={'issues':[]}
            return dict(response=json.dumps(answer),prompt_eval_count=8,eval_count=10)
        for profile in ('road','industry','solar'):
            with self.subTest(profile=profile),TemporaryDirectory() as tmp:
                f=Path(tmp)/profile
                f.mkdir()
                p=configure(collect(f,archive((sample/(profile+'.zip')).read_bytes())))
                p.update(edition=edition,cutoff='2025-06-30')
                save(f,'project',p)
                save(f,'status',dict(done=0))
                ref=dict(id='ref',url='https://example.invalid',agency='测试机构',name='虚构技术文件',number='',meaning='检查实施时段。',date='2020-01-01')
                research=dict(sources=[ref],matches={g['code']:[]for g in p['plan']})
                if edition in (14,15):
                    from fourteen.runtime import execute as run
                    source='fourteen.agents.research'
                else:
                    run=execute
                    source='twelve.flow.knowledge'
                with patch(source,return_value=research),patch('atlas.inference.switch'),patch('atlas.inference.structured',model):
                    run(f,p,True)
                r=read(f,'output')
                result=measure(f,word=edition in (13,14,15))
                self.assertEqual(result['work']['deepPublished'],result['work']['deep'])
                self.assertEqual(result['work']['tables'],9)
                self.assertEqual(len(Document(BytesIO(document(f,p,r))).tables),9)
                if edition in (14,15):
                    events=[json.loads(z) for z in (f/'tasks.jsonl').read_text().splitlines()]
                    self.assertEqual(len(set(z['role'] for z in events)),8)
                    self.assertTrue(r['lineage']['claims'])
                if edition in (13,14,15):
                    self.assertEqual(result['docx']['tables'],9)
                    self.assertEqual(len(r['quality']['semantics']),9)
                    self.assertTrue(all(x['checks'] and x['allocation'] for x in r['quality']['decisions']))
                    self.assertGreater(len(r['quality']['repairs']),0)
                r['spans'].clear()
                with self.assertRaisesRegex(ValueError,'全行覆盖'):verify(p,r)

class Arithmetic(TestCase):
    def test_abbreviation_and_shared_peak(self):
        from twelve.ambiguity import guard,FLAG
        g=[['时刻','作业','位置','最大浓度','范围'],['时刻','作业','位置','最大浓度','面积'],
           ['1h','开','北侧','30','100'],['2h','开','北','32','110'],['3h','开','北侧','60','120'],['3h','停','混合','','']]
        x=dict(grid=g,merges=[[4,5,4,6],[5,5,5,6]])
        data=list(peaks(g))
        guard(x,data)
        self.assertEqual([v['method']for v in data],[FLAG,FLAG])
        self.assertIn('列为32',data[0]['text'])
        self.assertNotIn('60',data[0]['text'])
        self.assertIn('共用合并栏',data[1]['text'])
        guard(x,data)
        self.assertEqual(len(data),2)

    def test_denominator(self):
        from twelve.details import shares,split_shares
        g=[['项目','长度','同左','同左'],['项目','总长','占用','比例（%）'],['甲','300','30','10'],['乙','50','10','20'],['丙','10','7','70']]
        self.assertIn('分项量最大的是甲',next(shares(g))['text'])
        g[3][3]='21'
        self.assertFalse(list(shares(g)))
        g=[['园区','方向','产品甲','同左','产品乙','同左','总量'],['园区','方向','吨','%','吨','%','吨'],
           ['东','总量','80','80','20','20','100'],['东','外运','40','50','15','75','55'],['东','内供','40','50','5','25','45']]
        self.assertIn('外运为15吨（75%）',next(split_shares(g))['text'])
        g[3][5]='15'
        self.assertFalse(list(split_shares(g)))

    def test_sparse_years(self):
        from twelve.details import yearly,period_extremes
        g=[['年度','甲','乙'],['2020','10','12'],['2025','30','20'],['2030','50','40'],['合计','160','72']]
        self.assertIn('90',next(yearly(g))['text'])
        g[-1][1]='90'
        self.assertFalse(list(yearly(g)))
        g=[['年','排放量','同左'],['年','东','西'],['2020','1','3'],['2021','1','4'],['2022','3','1'],['2023','2','2']]
        self.assertIn('并非同时',next(period_extremes(g))['text'])

    def test_grouped_changes(self):
        from twelve.details import period_columns,baseline,components,counts
        rows=[['车间','雨季','同左','旱季','同左'],['车间','水量','用电','水量','用电'],['甲','15','30','2','20'],['乙','13','40','8','20']]
        self.assertIn('相差13',next(period_columns(rows))['text'])
        g=[['产品','时段','数量','同左'],['产品','时段','东','西'],['成品','基期','5','8'],['成品','二期','8','6']]
        self.assertIn('方向相反',next(baseline(g))['text'])
        g=[['序号','车间','工序','水量'],['1','甲','冲洗','60'],['1','甲','小计','60'],['2','乙','冲洗','40'],['合计','','','100']]
        self.assertIn('60.00%',next(components(g))['text'])
        g[2][-1]='88'
        self.assertFalse(list(components(g)))
        g=[['时间','项目','缺陷总数','类型'],['时间','项目','缺陷总数','内伤'],['2020','件数','5','4'],['2021','件数','4','2'],['2022','件数','1','1'],['总计','件数','10','7.5']]
        self.assertIn('非整数',next(counts(g))['text'])

    def test_transposed_rates(self):
        from twelve.bounds import rate_rows,area_bins
        rows=[['项目','','甲','乙'],['产量','基期','40','25'],['产量','现期','20','50'],['产量','变化率','-50%','100%']]
        self.assertIn('甲由40变为20，表列变化率为-50%',rate_rows(rows)[0])
        rows[1][0]='价格'
        self.assertFalse(rate_rows(rows))
        bins=[['坡度','建设前','','建设后','','变化量',''],['']+['面积/ha','%']*3,
              ['缓坡','50','50','45','45','-5','-5'],['陡坡','50','50','55','55','5','5']]
        self.assertIn('缓坡组由50变为45（差额-5）',area_bins(bins)[0])
        bins[2][-1]='5'
        self.assertFalse(area_bins(bins))

    def test_unqualified_leader(self):
        from twelve.publication import rank_problem
        from twelve.analysis import ranked_rows
        data=ranked_rows([['分类','数量占比（%）','面积占比（%）'],['甲','44','30'],['乙','25','40'],['丙','31','30']])
        self.assertTrue(rank_problem('甲在面积上占优。',data))
        self.assertTrue(rank_problem('乙数量占比25%居首。',data))
        self.assertFalse(rank_problem('甲数量占比最高。',data))
        self.assertFalse(rank_problem('与乙相比，丙在数量上占优。',data))
        self.assertFalse(rank_problem('若甲在面积上占优，需再测。',data))

    def test_same_max_different_time(self):
        from twelve.publication import redundant
        rich=dict(method='按作业对象定位浓度与面积峰值',rows=[2,3],columns=[1,2,3],text='峰值为5，见于1h。峰值为6，见于2h。')
        old=dict(method='同工况下分别定位浓度与面积峰值',rows=[2,3],columns=[1,3],text='最大值为5，对应1h。最大值为6，对应2h。')
        self.assertEqual(redundant([rich,old]),{old['text']})
        self.assertFalse(redundant([rich,dict(old,text=old['text'].replace('2h','1h'))]))

    def test_two_metrics(self):
        g=[['分区','百分比（%）','同左'],['分区','数量','面积'],
           ['甲区','5','40'],['乙区','20','30'],['丙区','75','30']]
        a,b=rank(g)
        self.assertIn('丙区（75%）',a['text'])
        self.assertIn('45个百分点',b['text'])
        self.assertEqual(b['rows'],[3,4,5])
        self.assertEqual(b['columns'],[1,2,3])
        g[3][2]=''
        self.assertFalse(list(rank(g)))

    def test_load_rank(self):
        g=[['名称','风量（m³/h）','出口浓度（mg/m³）','排放速率（kg/h）','年运行时间（h）','污染物'],
           ['甲管','5000','20','0.1','1500','甲烷'],['乙管','20000','10','0.2','2000','甲烷']]
        self.assertIn('0.4吨',next(balances(g))['text'])
        g[2][5]='乙烷'
        self.assertFalse(list(balances(g)))
        g[2][3]='2'
        self.assertIn('差异',next(balances(g))['method'])

    def test_scenario_pairing(self):
        g=[['路线','年份','情景','总量'],['一线','2032','有工程','12'],['一线','2032','无工程','10']]
        self.assertIn('20.00%',next(scenarios(g))['text'])
        g[1][0]='二线'
        self.assertFalse(list(scenarios(g)))

    def test_nonmonotonic(self):
        g=[['工序','2015年','2017年','2019年'],['冲洗','5','17','9']]
        self.assertIn('2017年为17',next(series(g))['text'])
        g[0][2]='2017年（千克）'
        self.assertFalse(list(series(g)))

    def test_subset(self):
        g=[['年份','事件总数','类别','同左'],['年份','事件总数','甲','乙'],['2020','12','4','5']]
        self.assertIn('合计9',next(ledger(g))['text'])
        g[-1][2]=''
        self.assertFalse(list(ledger(g)))

    def test_protocol(self):
        g=[['断面','项目','水温'],['上','监测值1','18'],['中','监测值2','20'],['下','监测值3','19'],
           ['上','Sij','100'],['下','限值','60']]
        a=next(measurements(g))
        self.assertIn('3个',a['text'])
        self.assertNotIn('60',a['text'])
        self.assertIn('Sij',a['text'])

    def test_peak_scope(self):
        g=[['计算时刻','工况','最大浓度','范围'],['计算时刻','工况','最大浓度','面积'],
           ['2h','开','90','12'],['3h','开','60','17'],['5h','停','9','13']]
        a=next(peaks(g))
        self.assertIn('峰值时刻不同',a['text'])
        self.assertEqual(a['rows'],[3,4,5])

class Decisions(TestCase):
    def test_partial_repair_anchor(self):
        from twelve.planner import audit_graph
        change=dict(accepted=True,body='核实设施位置。核定联合工况。',code='概述与结论')
        note=dict(status='待核',line='核实设施位置。',why='核实范围',code='概述与结论')
        q=dict(issues=[],repairs=[change])
        r=dict(nodes=[dict(code='0.1',body=['核实设施位置。'])],analysis=dict(work={},edges=[]),quality=q,
               groups=[],audits=[note])
        audit_graph({},r)
        self.assertEqual(q['issues'][0]['code'],'0.1')
        self.assertFalse(change['retained'])
        self.assertTrue(change['partial'])
        self.assertEqual(change['published'],'核实设施位置。')

    def test_reject_needs_conflict(self):
        row=dict(status='冲突',quote='合计为20',why='总数相反')
        self.assertEqual(decision(row,'合计为20'),'冲突')
        self.assertEqual(decision(row,'合计为18'),'待核')
        self.assertEqual(decision(dict(row,why='数据正确，无误。'),'合计为20'),'待核')
        self.assertEqual(decision(dict(row,status='保留'),'合计为20'),'保留')
        self.assertTrue(relation('实测值为5.4%，高于9.7%。'))
        self.assertFalse(relation('实测值为5.4%，低于9.7%。'))

    def test_no_blind_removal(self):
        with TemporaryDirectory() as tmp:
            f=Path(tmp);r=dict(veto=[],audits=[])
            parts=dict(unit=['出水浓度为20。'])
            raw=dict(response=json.dumps(dict(issues=[dict(i=1,status='冲突',quote='浓度为20',why='与原文一致无误')])))
            with patch('atlas.inference.structured',return_value=raw):
                review(f,'2.1','浓度为20',parts,r)
            self.assertTrue(parts['unit'])
            self.assertFalse(r['veto'])
            self.assertEqual(r['audits'][0]['status'],'待核')

    def test_source_label_excluded(self):
        self.assertEqual(scrub('甲占比15%。','甲占比15%。',[],'',[],'1',set()),['甲占比15%。'])
        self.assertFalse(scrub('t300为甲。','甲',[],'',[],'1',set()))

    def test_empty_start(self):
        for name in ('generation-ab','research','output','lead-1-0','audit-x'):
            with self.subTest(name=name),TemporaryDirectory()as tmp:
                f=Path(tmp)
                save(f,name,{})
                with self.assertRaisesRegex(ValueError,'新项目'):execute(f,{},True)

    def test_methods(self):
        with TemporaryDirectory()as tmp,patch('atlas.library8.DB',Path(tmp)/'s.db'):
            result=browse({'scope':'methods','q':'排序'})
            self.assertTrue(result['rows'])
            b=ingest('技术资料.txt','采样后保存样本。'.encode())
            tag(b['id'],'road','guide')
            self.assertEqual(browse(dict(scope='books',kind='guide'))['total'],1)
            self.assertFalse(browse(dict(scope='books',kind='case'))['total'])

    def test_complete_row_shortlist(self):
        x=dict(grid=[['对象','位置']]+[[f'记录{i}',str(i)] for i in range(1,110)],merges=[])
        s,rows=select(x,[],'记录96',180)
        self.assertIn(97,rows)
        self.assertIn('记录96｜96',s)
        self.assertEqual(len(x['grid']),110)

    def test_small_projects(self):
        for key in ('industry','road','solar'):
            with self.subTest(key=key),TemporaryDirectory()as tmp:
                f=Path(tmp)
                p=configure(collect(f,archive((Path(__file__).parent/'examples'/(key+'.zip')).read_bytes())))
                idx,stats,graph,source,spans,jobs=prepare(p)
                self.assertEqual(graph['work']['tables'],9)
                self.assertFalse(jobs)
                self.assertTrue(graph['routes'])
                self.assertTrue(any(v['deep']for v in graph['plan'].values()))
                self.assertEqual(set(spans),set(source))
                for k,x in idx.items():
                    for v in stats[k]:
                        self.assertTrue(all(0<i<=len(x['grid'])for i in v['rows']))
                        self.assertTrue(all(0<i<=len(x['grid'][0])for i in v['columns']))
