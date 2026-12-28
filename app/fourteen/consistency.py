"""Record-level checks are run again on the assembled draft, including summary text."""
from collections import defaultdict
from decimal import Decimal
import re
from atlas.claims import sentences
from studio.rows import expanded_rows
from ten.checks import num
from fourteen.skills import column
from settings import check

UNITS={'m':('长度','1'),'米':('长度','1'),'km':('长度','1000'),'千米':('长度','1000'),
       'kg':('质量','1'),'t':('质量','1000'),'吨':('质量','1000'),'g':('质量','.001'),
       'kg/a':('年质量','1'),'t/a':('年质量','1000'),'吨/年':('年质量','1000'),
       'mg/L':('水浓度','1'),'μg/L':('水浓度','.001'),'m²':('面积','1'),'ha':('面积','10000'),
       'hm²':('面积','10000'),'公顷':('面积','10000'),'km²':('面积','1000000'),
       'kW':('功率','1'),'MW':('功率','1000'),'kV':('电压','1000'),'V':('电压','1')}

def convert(value,source,target):
    check(source in UNITS and target in UNITS,'单位未知')
    kind,scale=UNITS[source]
    check(UNITS[target][0]==kind,'量纲不相容')
    check(num(value),'非明确数值，不能按零计算')
    return Decimal(value)*Decimal(scale)/Decimal(UNITS[target][1])

def comparison(rows,header,a,b):
    """Return an ordered difference only for two fully identified, comparable observations."""
    check(a and b and set(a)==set(b) and all(rows[0].count(k)==1 and a[k] and b[k] for k in a),'比较条件缺失或不唯一')
    out=[]
    for label in (a,b):
        candidates=[(i,row) for i,row in enumerate(rows[1:],2) if all(row[rows[0].index(k)]==v for k,v in label.items())]
        check(len(candidates)==1,'比较对象需唯一')
        i,row=candidates[0]
        cols=[j for j,s in enumerate(rows[0]) if s.startswith(header+'（') and s.endswith('）')]
        check(len(cols)==1,'指标或计量单位不唯一')
        j=cols[0]
        value=row[j]
        unit=rows[0][j][len(header)+1:-1]
        check(unit in UNITS,'未登记单位')
        out.append(dict(row=i,col=j+1,unit=unit,value=value))
    check(out[0]['row']!=out[1]['row'],'同一行不可代替两个对象')
    x,y=out
    result=convert(x['value'],x['unit'],x['unit'])-convert(y['value'],y['unit'],x['unit'])
    return dict(inputs=out,formula='前项减后项',result=str(result),unit=x['unit'])

def compare_rows(p,params):
    item=next(v for v in p['items'] if v['id']==params['k'] and v['kind']=='table')
    rows=expanded_rows(item)
    i,j,c=[int(params[k]) for k in ('left','right','col')]
    check(1<i<=len(rows) and 1<j<=len(rows) and 1<c<=len(rows[0]),'请指定两条数据行与指标列')
    name=rows[0][0]
    label=rows[0][c-1].split('（')[0]
    check(name and label,'请选单层列名和明确计量单位')
    result=comparison(rows,label,{name:rows[i-1][0]},{name:rows[j-1][0]})
    check(result['inputs'][0]['col']==c,'请选带有完整单位的列')
    return dict(result,left=rows[i-1][0],right=rows[j-1][0],label=label)

def monitoring(p):
    found=defaultdict(list)
    for x in p['items']:
        if x['kind']!='table' or not re.search('监测.*(?:方案|计划|安排)',x['title']):continue
        rows=expanded_rows(x)
        i=column(rows[0],r'^(?:点位|监测点位|监测位置|监测点|监测断面)$')
        j=column(rows[0],r'^(?:监测项目|因子|指标|监测因子)$')
        if i is None or j is None:continue
        for rownum,row in enumerate(rows[1:],2):
            if 2<=len(row[i])<=30 and row[j] and row[j] not in ('无','—','-'):
                found[row[i]].append(dict(k=x['id'],rows=[rownum],columns=[i+1,j+1],indicator=row[j]))
    return found

def contradiction(line,registry):
    for name,refs in registry.items():
        direct=re.escape(name)+r'(?:仍|却|并|尚)?未(?:被)?(?:列入|纳入|列于)(?:本次|该)?监测(?:计划|方案|安排)(?:[，。；、]|$)'
        omission=r'(?:缺乏|没有|未见)对'+re.escape(name)+r'的(?:对应|相应)?(?:监测)?安排(?:[，。；]|$)'
        if not (re.search(direct,line) or ('监测计划' in line and re.search(omission,line))):continue
        if re.search(r'如果|若|假如|核实|是否|早期|原方案|原计划|此前|尚需|未必',line):continue
        if len(refs)>1:continue
        ref=refs[0]
        proposal=f"监测计划列有{name}，监测因子为{ref['indicator']}。"
        return dict(line=line,result='修订复审',why='原表中存在对应点位和监测因子',replacement=proposal,evidence=[ref])

def summary_context(p,base):
    """Do not let a truncated reference to one site represent the entire plan."""
    sites=monitoring(p)
    if not sites:return base
    for line in sentences(base):
        issue=contradiction(line,sites)
        if issue:base=base.replace(line,issue['replacement'])
    known=[name+'（'+refs[0]['indicator']+'）' for name,refs in sites.items() if name in base and len(refs)==1]
    if known:
        base+='\n原表确认已列入计划的点位及因子（计划不代表实测，不能根据节选推断其他点位缺失）：'+'、'.join(known)
    return base

def check_text(p,r):
    registry=monitoring(p)
    if not registry:return
    for n in r['nodes']:
        if n['proof'] or n.get('edited'):continue
        for i,para in enumerate(n['body']):
            for line in sentences(para):
                item=contradiction(line,registry)
                if item is None:continue
                record=dict(item,code=n['code'])
                n['body'][i]=n['body'][i].replace(line,item['replacement'],1)
                key=item['evidence'][0]['k']
                if key not in n['ids']:n['ids']=[*n['ids'],key]
                r['arbitrations'].append(record)
                r['veto'].append(dict(code=n['code'],line=line,reason=item['why']))
                check(not contradiction(item['replacement'],registry),'修订后点位记录仍然不符')
