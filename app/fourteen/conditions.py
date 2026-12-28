"""Reapply scenario conditions to summaries; keep source strength separate from exposure."""
import re
from collections import defaultdict
from atlas.claims import sentences
from studio.rows import expanded_rows

BEARINGS=('北','东北','东','东南','南','西南','西','西北')

def receptors(p):
    result=defaultdict(list)
    for x in p['items']:
        if x['kind']!='table':continue
        rows=expanded_rows(x)
        if not all(rows[0].count(k)==1 for k in ('名称','方位','功能')):continue
        a,b,c=[rows[0].index(k) for k in ('名称','方位','功能')]
        for j,row in enumerate(rows[1:],2):
            if row[b] in BEARINGS and len(row[a])>=2:
                result[row[a]].append((row[b],row[c],dict(k=x['id'],rows=[j],columns=[a+1,b+1,c+1])))
    return {k:rows[0] for k,rows in result.items() if len(rows)==1}

def assess(line,sites,cycles):
    if '平均每次' in line and '转运' in line and not re.search('按|假定|假设|折算|情景|若|条件',line.split('平均每次')[0]):
        direct=[ref for name,ref in cycles if name in line]
        if direct:
            return '还原折算前提','按每个计划周期转运一次、全年全部转出且库存无净变化估算，'+line,direct
    for name,(bearing,use,ref) in sites.items():
        if name not in line:continue
        wind=re.search(r'(东北|西北|西南|东南|北|南|东|西)风(?!向)',line)
        if wind and wind[1]==bearing and ('下风向'in line or '监测布点'in line):
            opposite=BEARINGS[(BEARINGS.index(bearing)+4)%8]
            if '监测布点'in line:
                return '监测布点须核实实际风场',f'确定{name}周边监测点位前，须核对排放口坐标、逐时风向和风速，并安排上风向对照点。',[ref]
            return '风向按来向定义',f'{name}位于{bearing}侧。{bearing}风由{bearing}向{opposite}吹送，不能据此把该点判作下风向受体。',[ref]
        if '主要风险源' in line and re.search('居住|教学|医疗|办公',use) and '距离' in line:
            return '区分受体与风险源',f'{name}位于{bearing}侧，功能为{use}，应作为受体核查。距离不能单独确定其暴露水平。',[ref]
        if '最不利情景为' in line and wind and '下风向'in line:
            return '风向不足以确定最不利工况',f'应核查{wind[0]}条件下{name}的暴露水平，并结合气象频率及扩散计算确定不利工况。',[ref]
    if '主要贡献于区域背景浓度' in line:
        return '年负荷不能直接确定受体暴露','年排放负荷取决于排放速率和运行时间。核定各排放口对环境浓度的贡献，仍需结合排放高度、气象资料和扩散计算。',[]

def causation(line,source):
    if line.endswith('，不得据此推断其他点位缺失。'):
        return '去除编制提示',line.split('，不得据此')[0]+'。',[]
    if re.search('若|可能|是否|假设|尚需|不能|不宜',line) and '直接导致' not in line:return
    if ('施工窗口' in line or '工序持续时间' in line) and re.search('数量|铺设密度|电压等级|组件',line):
        if re.search('施工进度|施工计划|日均产能|施工工期|工序持续时间',source):return
        if re.search('导致|源于|决定',line):
            if '电压等级' in line:
                return '缺少工期依据','电压等级不能确定作业时段。应结合设备安装计划和施工日志核实工序是否重叠。',[]
            head=re.split('，施工窗口|，[^，]*铺设密度|导致|施工窗口',line)[0]
            prefix=head+'。' if '，' in head and '布置' in head else ''
            return '数量不足以确定工期',prefix+'应结合施工进度、班组数量及作业效率核实工序持续时间，再判断噪声与扬尘排放时段是否重叠。',[]
    if '现状' in source and '工频' in line and '导致' in line and '投运后实测' not in source:
        obs=re.search(r'导致其(工频电场强度[^。]+)',line)
        if obs and '距' in line and '，处于' in line:
            return '现状测值不能归因于拟建设施',line.split('，处于')[0]+'。现状监测记录显示，该点'+obs[1]+'。应在投运后按相同点位复测，并记录负荷条件。',[]
        if '监测值' in line and '电磁' in line:
            return '区分现状与工程影响','工频电场与磁场现状监测可用于比较点位差异。判断拟建设施的影响还需核实设备布置、运行负荷和背景条件。',[]
    if '拟恢复' in source and '可能' in line and '直接导致' in line and '复原' in line:
        return '拟恢复面积不能直接判定效果','应叠合永久用地边界与拟恢复范围，核查未纳入恢复计划的地块用途及其原有功能。',[]

def reference_distance(line,source,distances):
    if '工频' not in line or '现状' not in source or '投运后实测' in source:return
    revised=re.sub('，(?:处于近场区域，)?受[0-9.]+(?:kV|千伏)电压等级影响，','，现状监测记录为',line)
    revised=revised.replace('因距离较近（','距离较近（').replace('，处于近场区域，','，')
    for name,value,wall in distances:
        if name not in line:continue
        term='距(?:源|'+re.escape(wall[:-2])+')'+r'(?=\s*'+re.escape(value)+r'\s*(?:米|m))'
        revised=re.sub(term,'距'+wall,revised)
    if revised!=line:return '测距基准与背景条件需分开',revised,[]

def restore(p,r):
    sites=receptors(p)
    distances=[]
    for item in p['items']:
        if item['kind']!='table' or '名称' not in item['grid'][0]:continue
        header=item['grid'][0]
        for i,label in enumerate(header):
            m=re.fullmatch('距(.{2,10}围墙)距离（(?:m|米)）',label)
            if not m:continue
            for row in expanded_rows(item)[1:]:
                name=row[header.index('名称')]
                if name in sites and re.fullmatch(r'\d+(?:\.\d+)?',row[i]):
                    distances.append((name,row[i],m[1]))
    source=p['brief']+''.join(x['title']+str(x['grid'][0]) for x in p['items'] if x['kind']=='table')
    cycles=[(v['subject'],dict(k=k,rows=v['rows'],columns=v['columns'])) for k,values in r['stats'].items()
            for v in values if v['method']=='年度产生量与周期折算']
    seen=set()
    for n in r['nodes']:
        if n['proof'] or n.get('edited'):continue
        for i,s in enumerate(n['body']):
            for line in sentences(s):
                fix=assess(line,sites,cycles) or causation(line,source)
                basis=reference_distance(fix[1] if fix else line,source,distances)
                if basis:fix=(fix[0],basis[1],fix[2]) if fix else basis
                if not fix:continue
                why,new,proof=fix
                if new in seen and n['body'][i].replace(line,'',1).strip():
                    new=''
                if new:seen.add(new)
                r['veto'].append(dict(code=n['code'],line=line,reason=why))
                r['arbitrations'].append(dict(code=n['code'],line=line,result='条件修订' if new else '撤回',why=why,replacement=new,evidence=proof))
                n['ids']=list(dict.fromkeys(n['ids']+[ref['k']for ref in proof]))
                n['body'][i]=n['body'][i].replace(line,new,1)
