"""Typed checks. Operators only see their source table and must disclose assumptions."""
from collections import defaultdict
from decimal import Decimal as D
import re
from studio.rows import expanded_rows
from ten.checks import num,fmt
from twelve.analysis import fact

def column(header,pattern):
    ix=[i for i,s in enumerate(header) if re.search(pattern,s)]
    if len(ix)==1:return ix[0]

def movement(rows):
    h=rows[0]
    amount=column(h,r'产生量.*(?:t/a|吨/年|吨／年)')
    period=column(h,r'(?:转运|外运|清运)(?:频率|周期|频次)')
    label=column(h,r'^(?:名称|种类|类别|废物名称|固废名称)$')
    if None in (amount,period,label):return
    for i,row in enumerate(rows[1:],2):
        cycles={'每年':1,'每季度':4,'每季':4,'每月':12}.get(re.sub('(?:1|一)次$','',row[period]))
        if not cycles or not num(row[amount]) or D(row[amount])<0 or not row[label]:continue
        mean=D(row[amount])/cycles
        value=fmt(round(mean,4)) if mean>=D('0.0001') else fmt(mean)
        msg=(f'{row[label]}年产生量为{row[amount]}吨。按{row[period].removesuffix("一次").removesuffix("1次")}转运一次、全年全部转出且库存无净变化的情景，'
             f'年产生量除以{cycles}次，平均每次约{value}吨。实际批量和峰值库存还需核对转运联单与出入库台账。')
        yield dict(fact('年度产生量与周期折算',msg,[i],[label+1,period+1,amount+1]),
                   formula='年产生量 ÷ 假定年转运次数',operand=[row[amount],cycles],result=str(mean),
                   subject=row[label],unit='吨/次',condition='每周期一次、无库存净变化')

def panels(rows):
    """One proportion per site, period and size band, preserving each site's sign."""
    if len(rows)<4 or not any(re.search('百分数|占比|百分比',s) for s in rows[0]):return
    t=column(rows[0],'^时段$|^时期$')
    key=column(rows[0],'^范围$|^粒径级$|^粒径范围$')
    if None in (t,key):return
    groups=defaultdict(dict)
    for i,r in enumerate(rows[2:],3):
        if 'mm' not in r[key] or not re.search('[<>≤≥＜＞]',r[key]):continue
        if r[t] in groups[r[key]]:return
        groups[r[key]][r[t]]=i
    for band,obs in groups.items():
        if len(obs)!=2 or '多年平均' not in obs:continue
        b=obs['多年平均']
        when=next(s for s in obs if s!='多年平均')
        if not re.fullmatch(r'\d{4}[年]?[-～—至]\d{4}年?',when):continue
        c=obs[when]
        parts=[];cols=[];delta={}
        for j,name in enumerate(rows[1]):
            if j in (t,key) or not name or name=='同左' or len(name)>20:continue
            x,y=rows[b-1][j],rows[c-1][j]
            if not all(num(z) and 0<=D(z)<=100 for z in (x,y)):continue
            d=D(y)-D(x)
            if name in delta:break
            delta[name]=str(d)
            parts.append(name+(('高' if d>0 else '低')+fmt(abs(d))+'个百分点' if d else '相同'))
            cols.append(j+1)
        else:
            if 2<=len(parts)<=10:
                msg=f'以各站多年平均占比为基准，{when}粒径为{band}的组别中，'+'，'.join(parts)+'。上述差值反映统计时段与基准的差别，不能据此认定逐年变化。'
                yield dict(fact('同组跨期百分点差',msg,[b,c],[key+1,t+1,*cols]),formula='分期占比 − 多年平均占比',
                           result=delta,subject=band,unit='百分点',condition=when)

def balance(rows):
    h=rows[0]
    keys=[column(h,s) for s in ('^来源$|^废水类别$|^环节$|^工序$','产生量|进水量|^水量[（(]','回用量','排放量|外排量')]
    if None in keys or len(set(keys))<4:return
    k,a,b,c=keys
    units=[re.findall(r'[（(](.*?)[)）]',h[j]) for j in (a,b,c)]
    if not units[0] or units.count(units[0])!=3:return
    for i,r in enumerate(rows[1:],2):
        if not r[k] or not all(num(r[j]) for j in (a,b,c)):continue
        diff=D(r[a])-D(r[b])-D(r[c])
        msg=f'{r[k]}按产生量扣除回用量和外排量，差额为{fmt(diff)}{units[0][0]}。'
        msg+='需核实损耗、储存和其他去向。' if diff else '该结果仅核对列示流量关系，处理效果须结合进出水水质判断。'
        yield dict(fact('分流平衡',msg,[i],[j+1 for j in keys]),formula='产生量 − 回用量 − 外排量',result=str(diff),subject=r[k],unit=units[0][0])

OPERATORS=(movement,panels,balance)

def extend(idx,stats):
    for k,x in idx.items():
        if x['kind']!='table' or any('隔离' in z['method'] for z in stats[k]):continue
        rows=expanded_rows(x)
        additions=[value for op in OPERATORS for value in op(rows)]
        stats[k][:0]=additions

def resolve(line,facts):
    """A model's objection can neither overrule arithmetic nor prove a missing premise."""
    periodic=[v for v in facts if v['method']=='年度产生量与周期折算']
    if periodic and any(v['subject'] in line for v in periodic) and re.search('低频高量|高频低量|单次.{0,12}(偏低|较低|较高|更高|更低|量小|量大)',line) and not re.search('不能|尚需|无法|假设|不宜',line):
        return '撤回','年量与周期不足以确认实际单批转运量',periodic
    if re.search('粗颗粒|粗粒组',line) and re.search('上升|升高|升至|增加',line):
        selected=[z for z in facts if z['method']=='同组跨期百分点差' and re.match(r'^[dD粒径\s]*[>＞]',z['subject'].strip())]
        if len(selected)==1:
            changes={n:D(v) for n,v in selected[0]['result'].items() if n in line}
            if len(changes)>=2 and all(v>0 for v in changes.values()) and not re.search('逐年|持续|下降|降低|减少|未上升|不会|不升|并非|没有|未见|并未|未增加|无明显|不是',line):
                return '方向相符','同组各对象相对基准的差值均为正，其他判断另核',selected
    if re.search('气相|废气|挥发性有机物|非甲烷总烃',line) and '地表水环境》' in line and not re.search('径流|废水|水体|水质|水环境风险|排水',line):
        return '撤回','气态排放推论缺少对应介质依据',[]
    return '待核','需查原始依据与适用条件',[]
