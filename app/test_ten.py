import json,unittest,zipfile
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from studio.store import read,save
from studio.intake import collect
from studio.render import document
from ten.planning import configure,detect
from ten.run import tasks
from ten.author import screen
from ten.arbitration import unsupported
from ten.evidence import calculate,connect
from ten.checks import metrics
from ten.knowledge import eligible
from ten.catalog import PROFILES,TOPICS
from ten.research import selected
from ten.review import build,assess,store,amend
from ten.api import append as add

def table(title,grid):
    return dict(id='1',title=title,grid=grid,merges=[],kind='table',source=title)

def case(name,*items):
    for j,x in enumerate(items,1):x['id']=str(j)
    return configure(dict(name=name,brief='',items=list(items),edition=10,revision=1,sources=[],cutoff='2025-01-01'))

def data(title):return table(title,[['点位','距离（m）'],['东面','23'],['西面','11']])

class Planner(unittest.TestCase):
    def test_industries(self):
        for k in PROFILES:
            if k=='general':continue
            p=case('东城'+PROFILES[k]['assets'][0]+'项目',data('建设内容'))
            self.assertEqual(p['profile'],k)
            self.assertTrue(set(PROFILES[k]['topics'])<={q['name'] for q in p['needs']})
    def test_mixed(self):
        p=case('涂装生产线配套光伏项目',data('工艺与原辅料'),data('光伏组件与阵列'))
        self.assertTrue(p['related'])
        self.assertEqual({a['key'] for a in p['outline']},{'process','power'})
    def test_unknown(self):
        p=case('甲项目',data('测试记录'))
        self.assertTrue(p['pending'] and p['confirm'])
        configure(p,'general',{'1':'敏感目标'})
        self.assertFalse(p['pending']or p['confirm'])
        self.assertRaises(ValueError,configure,p,'auto',{'1':'不存在'})
    def test_no_empty_heading(self):
        p=case('公路改建',data('沿线交通噪声'))
        self.assertEqual(len(p['outline']),1)
        self.assertEqual(p['outline'][0]['key'],'impacts')
    def test_blank_field(self):
        p=case('光伏项目',table('光伏阵列',[['分区','装机容量','面积'],['东侧','8','']]))
        v=next(x for x in p['needs'] if x['name']=='阵列与用地')
        self.assertEqual(v['status'],'核对字段')
        self.assertIn('面积/占地',v['missing'])
    def test_reconfigure_media(self):
        p=case('风电场工程',data('风机参数'),dict(title='风机参数',kind='image'))
        configure(p,p['profile'])
        self.assertEqual(p['items'][0]['media'],['2'])
    def test_full_batches(self):
        item=table('声环境现状',[['点位','数值']]+[['监测断面'+str(i),str(i)]for i in range(1800)])
        jobs=list(tasks(case('省道公路',item)))
        self.assertGreater(len(jobs),2)
        self.assertEqual([n for x in jobs for n in range(x['a'],x['b']+1)],list(range(1,1802)))
    def test_links(self):
        p=case('公路改建',data('交通量'),data('监测计划'))
        for x in p['items']:x['grid'][1][0]='学校东门'
        self.assertEqual(connect(p)['1.1'][0]['objects'],['学校东门'])
    def test_manual_supplement(self):
        with TemporaryDirectory()as t:
            f=Path(t)
            p=case('公路改建',data('监测计划'))
            add(f,p,[('桥涵布置.csv','桥名,里程\n一桥,3'.encode())])
            self.assertEqual(len(read(f,'project')['items']),2)

class Audit(unittest.TestCase):
    def test_same_project(self):
        with patch('ten.knowledge.catalogue',return_value=[dict(name='北山水库工程送审版.docx',id='a')]):
            self.assertEqual(eligible(case('某市北山水库工程',data('建设内容'))),{})
    def test_routing(self):
        p=case('南方公路扩建',data('交通噪声'))
        ids={x[0] for x in selected(p)}
        self.assertTrue({'sound','road'}<=ids)
        self.assertFalse({'pv','river','profile','approval'}&ids)
    def test_exclude(self):
        self.assertTrue(unsupported('主要影响涉及泊位。','公路工程'))
        self.assertFalse(unsupported('主要影响涉及泊位。','港口泊位'))
        self.assertTrue(unsupported('《不存在的文件》提出要求。',''))
    def test_filter(self):
        out=[]
        lines=screen('该段长度为9公里。该段长度为1公里。','1公里',out)
        self.assertEqual(lines,['该段长度为1公里。'])
    def test_different_units(self):
        item=table('排气筒',[['编号','排放速率（g/h）','年运行时间（h）'],['A','50','2300']])
        self.assertEqual(metrics(item),[])
        item['grid'][0][1]='排放速率（kg/h）'
        self.assertIn('115吨',metrics(item)[0]['text'])
        item['grid'][1][1]=''
        self.assertEqual(metrics(item),[])
    def test_chart(self):
        item=data('发电量')
        item['kind']='chart'
        item['grid'].append(['南面',''])
        self.assertEqual(metrics(item)[0]['rows'],[3,2])
    def test_temperature(self):
        item=table('下泄水温（℃）',[['月份']+list(map(str,range(1,13))),['天然水温']+['10']*12,['下泄水温']+['9']*11+['12']])
        self.assertIn('12月',metrics(item)[0]['text'])
    def test_merges(self):
        item=table('环保投资（万元）',[['项目','金额'],['A','15'],['B',''],['C','4'],['合计','20']])
        item['merges']=[[2,2,2,3]]
        self.assertIn('相差1万元',metrics(item)[0]['text'])
    def test_invalid_totals(self):
        item=table('长度统计',[['名称','区间（km）',''],['','线路长度','比例'],['甲','1','25'],['乙','3','75'],['小计','5','100']])
        self.assertIn('相差1km',metrics(item)[0]['text'])
    def test_revision_and_docx(self):
        p=case('南坡公路',data('交通噪声'))
        g=dict(**p['plan'][0],parts=dict(synthesis=['交通情况。'],effect=['影响情况。'],action=['调查安排。']),units={'1':['东面距离为23米。']},links=[])
        r=dict(edition=10,revision=1,overview=dict(parts={k:['拟建工程。']for k in ('background','issues','conclusion','limits')}),
                research=dict(sources=[],matches={'1.1':[]}),groups=[g],chapters={'1':dict(parts=dict(lead=['拟建工程。'],judgment=['结合后续调查分析。']))},
                stats={'1':[]},veto=[])
        r['nodes']=build(p,r)
        with TemporaryDirectory()as t:
            f=Path(t)
            store(f,p,r)
            self.assertEqual(r['quality']['trace'][0]['row'],2)
            self.assertRaises(ValueError,amend,f,p,1,'1.1.1','东面距离为100米。')
            self.assertEqual(amend(f,p,1,'1.1.1','西面距离为11米。'),2)
            self.assertRaises(ValueError,amend,f,p,1,'1.1.1','更新说明。')
            self.assertIn('西面距离为11米。',zipfile.ZipFile(BytesIO(document(f,p,read(f,'output')))).read('word/document.xml').decode())
class Matching(unittest.TestCase):
    def test_month(self):
        from ten.alignment import coordinate_claim
        item=table('月度记录',[['工段']+[str(m)+'月'for m in range(1,13)],['甲区','2','2','1']+['1']*9])
        self.assertTrue(coordinate_claim('1-3月均为2。',item))
        self.assertFalse(coordinate_claim('1-2月均为2。',item))
    def test_columns(self):
        from ten.alignment import coordinate_claim
        item=table('用量',[['工段','南厂区','北厂区'],['物料','0','32']])
        self.assertTrue(coordinate_claim('南厂区、北厂区分别为32和0。',item))
        self.assertFalse(coordinate_claim('南厂区、北厂区分别为0和32。',item))
        item['grid'][1][1]=''
        self.assertTrue(coordinate_claim('南厂区、北厂区分别为0和32。',item))
class Delivery(unittest.TestCase):
    def test_reject_unsupported_plan_or_limit(self):
        from ten.polish import finalize
        n=dict(level=1,title='概述',code='0',proof=False,ids=[],body=['国家规划纲要要求改造。达到相关标准。拟开展基线监测。'])
        r=dict(groups=[],nodes=[n],veto=[])
        finalize(r)
        self.assertEqual(n['body'],['拟开展基线监测。'])
    def test_index(self):
        from ten.references import locate,annotated
        p=case('工业园建设',data('生产工艺'),data('环境监测计划'))
        a=dict(level=1,code='1',ids=['1','2'],body=['厂内设置原料库。'],assets=[])
        b=dict(level=3,code='1.1.1',ids=['2'],body=['先核对原始数据。'],assets=['2','1'])
        locate(p,dict(nodes=[a,b]))
        self.assertIn('参见表1-1',annotated(b)[0])
    def test_hazard(self):
        from ten.polish import direct_read
        a=table('分类要求',[['类别','优','普通'],['管理等级','甲','乙']])
        self.assertIn('普通对应乙',direct_read(a)[0]['text'])
    def test_arrival(self):
        from ten.polish import direct_read
        a=table('受体',[['目标名称','到达时间/h'],['甲','4h20min'],['乙','2h']])
        self.assertIn('甲的列示值为4h20min',direct_read(a)[0]['text'])
