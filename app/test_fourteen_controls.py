"""Cross-sector counterexamples for release checks. No project-specific dispatch."""
import unittest
from decimal import Decimal as D
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory
from fourteen.agents import scope,follow
from fourteen.consistency import comparison,convert,contradiction,monitoring,compare_rows,check_text
from fourteen.skills import resolve,panels
from studio.intake import collect,archive
from ten.planning import configure
from twelve.inputs import prepare

class Controls(unittest.TestCase):
    def test_each_sector(self):
        for typ,field,u,v in [
                ('航道','整治长度','km','m'),('水库','淹没面积','ha','m²'),('道路','路段长度','m','km'),
                ('工业','排放质量','t/a','kg/a'),('光伏','装机容量','MW','kW')]:
            with self.subTest(typ):
                a,b=[dict(地点=n) for n in ('甲区','乙区')]
                rows=[['地点',field+'（'+u+'）'],['甲区','10'],['乙区','4']]
                self.assertEqual(comparison(rows,field,a,b)['result'],'6')
                self.assertEqual(comparison([row[::-1] for row in rows],field,a,b)['result'],'6')
                with self.assertRaises(ValueError):comparison(rows+[['甲区','6']],field,a,b)
                scaled=[['地点',field+'（'+v+'）'],['甲区',str(convert('10',u,v))],['乙区',str(convert('4',u,v))]]
                self.assertEqual(convert(comparison(scaled,field,a,b)['result'],v,u),D(6))
                self.assertEqual(comparison(rows,field,b,a)['result'],'-6')
                with self.assertRaises(ValueError):comparison(rows[:-1],field,a,b)
                rows[2][1]=''
                with self.assertRaises(ValueError):comparison(rows,field,a,b)
                rows[2][1]='0'
                self.assertEqual(comparison(rows,field,a,b)['result'],'10')
        with self.assertRaises(ValueError):convert('9','t/a','t')

    def test_comparison_tool(self):
        p=dict(items=[dict(kind='table',id='1',merges=[],grid=[['流域','面积（ha）'],['甲','2.2'],['乙','2']])])
        q=dict(k='1',col=2,left=2,right=3)
        self.assertEqual(compare_rows(p,q)['result'],'0.2')
        with self.assertRaises(ValueError):compare_rows(p,dict(q,col=3))

    def test_missing_and_present(self):
        p=dict(items=[dict(kind='table',id='3',title='运行监测计划',merges=[],
                           grid=[['因子','点位'],['声级','甲学校'],['颗粒物','乙村']])])
        reg=monitoring(p)
        bad='甲学校未列入监测计划。'
        self.assertEqual(contradiction(bad,reg)['evidence'][0]['rows'],[2])
        for sentence in ('若甲学校未列入监测计划。','丙村未列入监测计划。','甲学校未列入监测计划草案。'):
            self.assertFalse(contradiction(sentence,reg))
        r=dict(nodes=[dict(body=[bad],proof=False,ids=[],code=str(i),edited=(i==1))for i in range(2)],veto=[],arbitrations=[])
        check_text(p,r)
        self.assertEqual(r['nodes'][1]['body'],[bad])
        self.assertIn('声级',r['nodes'][0]['body'][0])
        self.assertEqual(len(r['arbitrations']),1)

    def test_failed_certificate(self):
        with patch('fourteen.agents.get',side_effect=OSError('证书校验失败')):
            event=follow(dict(url='https://example.invalid',date='2020-01-01',name='示例'))
        self.assertIn('证书',event['reason'])
        self.assertNotIn('digest',event)

    def test_scenario_scope(self):
        with TemporaryDirectory() as tmp:
            p=collect(Path(tmp),archive((Path(__file__).parent/'examples'/'road.zip').read_bytes()))
            p.update(edition=14)
            scope(p,['施工','运行'])
            configure(p,'road')
            self.assertTrue(all('施工、运行' in v['objectives'][0] for v in prepare(p)[2]['mandates'].values()))
            with self.assertRaises(ValueError):scope(p,['未知'])
            scope(p,[])
            self.assertNotIn('scope',p)

    def test_mixed_and_unclassified(self):
        with TemporaryDirectory() as tmp:
            p=collect(Path(tmp),archive((Path(__file__).parent/'examples'/'solar.zip').read_bytes()))
            p.update(edition=14,name='山区公路光伏联合工程',brief='公路桥梁路基交通量')
            p['items'][0]['title']+=' 公路桥梁路基交通量'
            configure(p,'solar')
            self.assertIn('road',p['related'])
            self.assertTrue(prepare(p)[2]['mandates'])
            p.update(name='实验工程',brief='新项目')
            p['items']=[dict(p['items'][0],grid=[['标签','数量'],['甲','3']],title='待分类',merges=[])]
            configure(p,'auto')
            self.assertTrue(p['confirm'])
            self.assertEqual(p['profile'],'general')
