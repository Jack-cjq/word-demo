"""Keep hypotheses and observed values distinct from established conditions or limits."""
import re
from decimal import Decimal as D
from ten.checks import num
from studio.rows import expanded_rows
from atlas.claims import sentences

def parameters(p):
    data=[]
    policy=[]
    for t in p['items']:
        if t['kind']!='table':continue
        if re.search('标准|限值|阈值|控制指标',t['title']):policy.extend(''.join(row) for row in t['grid'])
        if '预测' not in t['title']:continue
        grid=expanded_rows(t)
        for i,row in enumerate(grid[1:],2):
            if len(row[0])<2:continue
            for j,(col,val) in enumerate(zip(grid[0],row),1):
                unit=re.search(r'[（(](%|dB(?:（A）|\(A\))?|mg/L|mg/m³)[)）]',col)
                if unit and num(val):
                    data.append((row[0],unit[1],D(val),dict(k=t['id'],rows=[i],columns=[1,j])))
    return data,''.join(policy)+p['brief']

def qualify(line,raw,targets):
    if '地形' in line and '占地' in line and '地形' not in raw and not re.search('若|或因|可能|核查|尚需|待核',line):
        revised=re.sub(r'因地形[^，。；]*，(?:导致)?[^，。；]+，(?=(?:永久|临时)占地)','',line)
        revised=re.sub(r'地形(?:相对|较为)?平缓，同等','在同等',revised)
        if revised!=line:
            return '未见地形和线形证据',revised+'判别占地差异的原因还需核对地形测量成果和设计横断面。',[]
    if re.search('地形.{0,28}(?:导致|决定).{0,20}(?:关键变量|关键因素)',line) and '地形' not in raw:
        return '地形影响须验证','地形起伏及线形变化是否扩大开挖范围，需结合设计横断面和现场测量结果判断。',[]
    if '声级' in line and '进一步超标' in line and '超标' not in raw:
        return '未明确原有超限条件',line.replace('进一步超标','进一步上升，是否超标需对照适用限值'),[]
    data,policy=targets
    test=re.search(r'若([^，。；]{0,12})超过\s*(\d+(?:\.\d+)?)\s*(dB(?:\(A\))?|%|mg/L|mg/m³)',line)
    if not test or re.search('标准|限值|阈值|预警值|建议值',line) or test[2]+test[3] in policy:return
    matches=[ref for subject,u,v,ref in data if subject in line and test[3]==u and v==D(test[2])]
    if not matches:return
    revised=re.sub(r'每[一二三四五六七八九十\d]+年复核','应根据监测计划复核',line)
    revised=re.sub(r'超过\s*'+re.escape(test[2])+r'\s*'+re.escape(test[3]),'高于同工况预测值',revised)
    revised=revised.rstrip('。')+'。预测值仅用于检验预测偏差，采取措施前还须核对适用标准与受体的实际使用条件。'
    return '预测值不能直接充作行动阈值',revised,matches

def screen(p,r):
    raw=p['brief']+''.join(str(v.get('grid',[])) for v in p['items'])
    targets=parameters(p)
    explained=set()
    for n in r['nodes']:
        if n.get('edited') or n['proof']:continue
        for i,para in enumerate(n['body']):
            for line in sentences(para):
                change=qualify(line,raw,targets)
                if not change:continue
                why,new,refs=change
                if why in explained and (refs or '判别占地差异' in new):
                    new=new.split('。预测值仅用于')[0].split('。判别占地差异')[0].rstrip('。')+'。'
                explained.add(why)
                n['body'][i]=n['body'][i].replace(line,new,1)
                r['arbitrations'].append(dict(code=n['code'],line=line,result='条件修订',why=why,
                                               replacement=new,evidence=refs))
                r['veto'].append(dict(code=n['code'],line=line,reason=why))
                n['ids']=list(dict.fromkeys(n['ids']+[v['k']for v in refs]))
