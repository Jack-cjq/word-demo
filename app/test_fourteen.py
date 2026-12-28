"""Small counterexamples for task execution, selective reuse, audit and human workflows."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json
from uuid import uuid4
from fourteen import agents,changes
from fourteen.skills import movement,panels,balance,resolve
from fourteen.runtime import Scheduler,execute
from fourteen.evidence import Evidence
from studio.store import read,save
from studio.intake import collect,archive
from ten.review import amend
from ten.planning import configure
from ten.run import fingerprint

class Numerics(TestCase):
    def test_intervals(self):
        grid=[['名称','转运周期','年产生量（t/a）'],['甲类','每月','8.6'],['乙类','每季度','1.2']]
        items=list(movement(grid))
        self.assertGreater(float(items[0]['result']),float(items[1]['result']))
        self.assertIn('情景',items[0]['text'])
        self.assertEqual(resolve('甲类高频低量转运。',items)[0],'撤回')
        self.assertNotEqual(resolve('不能判断单次量较低。',items)[0],'撤回')
        grid[0][2]='年产生量（kg）'
        self.assertFalse(list(movement(grid)))

    def test_periods(self):
        data=[['范围','时段','百分数','同左'],['范围','时段','甲站','乙站'],
              ['d＞1mm','多年平均','6.9','9.6'],['d＞1mm','2001-2010年','14.3','37.1']]
        facts=list(panels(data))
        self.assertEqual(facts[0]['result'],{'甲站':'7.4','乙站':'27.5'})
        text='甲站和乙站粗颗粒比例上升。'
        self.assertEqual(resolve(text,facts)[0],'方向相符')
        self.assertEqual(resolve('逐年'+text,facts)[0],'待核')
        data[3][3]='0'
        self.assertEqual(resolve(text,list(panels(data)))[0],'待核')
        data[3][3]=''
        self.assertFalse(list(panels(data)))

    def test_mass_balance(self):
        rows=[['来源','外排量(t)','进水量(t)','回用量(t)'],['清洗','1','4','2']]
        self.assertEqual(list(balance(rows))[0]['result'],'1')
        rows[0][3]='回用量(kg)'
        self.assertFalse(list(balance(rows)))

    def test_alignment(self):
        a=dict(id='1',kind='table',grid=[['名称','量'],['甲区','201.8'],['乙区','301.8']],merges=[])
        b=dict(a,id='2')
        ev=Evidence(dict(items=[a,b]),{},[])
        self.assertEqual(ev.locate('甲区201.8，乙区301.8。',['1'])[0],'跨行候选')
        self.assertEqual(ev.locate('甲区201.8。',[])[0],'同值待辨')
        self.assertEqual(ev.locate('甲区-201.8。',[])[0],'需补查')
        self.assertEqual(ev.locate('甲区201.8。',['1'])[1][0]['cols'],[2])

    def test_medium(self):
        self.assertEqual(resolve('废气评估依据《地表水环境》。',[])[0],'撤回')
        self.assertNotEqual(resolve('废气治理废水参见《地表水环境》。',[])[0],'撤回')

class Projects(TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        rootpatch=patch('fourteen.changes.ROOT',self.root)
        rootpatch.start();self.addCleanup(rootpatch.stop)
        self.f=self.root/uuid4().hex
        self.f.mkdir()
        self.p=configure(collect(self.f,archive((Path(__file__).parent/'examples'/'road.zip').read_bytes())))
        self.p.update(edition=14,cutoff='2025-06-30',id=self.f.name)
        save(self.f,'project',self.p)
        save(self.f,'status',dict(done=0))
        self.counter=0

    def run_model(self,f,first=True):
        def model(f,data,stage):
            from atlas.inference import log
            log(f,stage=stage,seconds=.1,tokens=10,out=10)
            result={}
            for field in data['format']['required']:
                self.counter+=1
                result[field]=chr(21000+self.counter)+'区若调整施工时段可能影响受体，需核查并调整监测安排。'
            if stage=='独立审查':result={'issues':[]}
            return dict(response=json.dumps(result),prompt_eval_count=10,eval_count=10)
        p=read(f,'project')
        research=dict(matches={g['code']:[] for g in p['plan']},sources=[dict(id='demo',agency='模拟机构',sha='demo',name='模拟要求',date='2024-03-20',url='https://example.invalid',meaning='适用时段须核对。',number='')],cutoff=p['cutoff'])
        with patch('fourteen.agents.research',return_value=research),patch('atlas.inference.switch'),patch('atlas.inference.structured',model):
            execute(f,p,first)
        return read(f,'output')

    def test_lock_branch(self):
        r=self.run_model(self.f)
        node=next(n for n in r['nodes'] if n['level']==1)
        text='若施工范围改变，需重新核实敏感点距离。'
        amend(self.f,self.p,1,node['code'],text)
        after=read(self.f,'output')
        self.assertTrue(after['quality']['locks'])
        with self.assertRaisesRegex(ValueError,'刷新'):amend(self.f,self.p,1,node['code'],text)
        t=next(a for a in self.p['items'] if '路线与路基' in a['title'])
        new=changes.fork(self.f,self.p,dict(revision=2,k=t['id'],row=2,col=2,value='5.2'))
        child=self.run_model(self.root/new)
        self.assertEqual(child['nodes'][0]['body'],[text])
        self.assertTrue(child['history'][0]['affected'])
        self.assertTrue(child['history'][0]['retained'])
        self.assertEqual(read(self.f,'report-1'),r)
        self.assertNotEqual(read(self.f,'project'),read(self.root/new,'project'))
        self.assertTrue(child['quality']['revisit'])

    def test_no_old_cache(self):
        save(self.f,'generation-old',{})
        with self.assertRaisesRegex(ValueError,'全新上传'):Scheduler(self.f,self.p,True)

    def test_reject_changed(self):
        Scheduler(self.f,self.p,True)
        with self.assertRaisesRegex(ValueError,'指纹'):Scheduler(self.f,dict(self.p,name='变更'),False)

    def test_error_and_resume(self):
        with patch('fourteen.agents.research',side_effect=ValueError('核验失败')):
            with self.assertRaisesRegex(ValueError,'核验失败'):execute(self.f,self.p,True)
        self.assertIn('失败',(self.f/'tasks.jsonl').read_text())
        self.assertTrue(self.run_model(self.f,False)['nodes'])

    def test_permissions(self):
        s=Scheduler(self.f,self.p,True)
        for role,tool,deps in [('专业研判','全表复算',[]),('计算分析','全表复算',['unknown'])]:
            with self.assertRaisesRegex(ValueError,'依赖'):s.call('x',role,tool,deps,str,3)

    def test_review(self):
        r=self.run_model(self.f)
        uid=next(iter(r['lineage']['claims']))
        form=dict(action='保留并说明',claim=uid,note='已经核对',revision=1)
        self.assertEqual(changes.decide(self.f,self.p,form),2)
        with self.assertRaisesRegex(ValueError,'刷新'):changes.decide(self.f,self.p,form)
        self.assertIn(uid,read(self.f,'output')['quality']['manual'])

    def test_method_review(self):
        save(self.f,'output',dict(revision=2))
        topic=self.p['plan'][0]['topic']
        changes.propose(self.f,self.p,dict(topic=topic,body='核查监测点位与实际作业期的关系。'))
        self.assertFalse(changes.accepted(self.p))
        row=changes.library()[0]
        changes.moderate(dict(id=row['id'],action='发布',note='已核对适用范围'))
        self.assertEqual(len(changes.accepted(self.p)),1)
        self.assertFalse(changes.accepted(dict(self.p,profile='solar')))
        changes.moderate(dict(id=row['id'],action='撤销',note='更新了核查条件'))
        self.assertFalse(changes.accepted(self.p))
