"""Check whether a claimed range, assignment, or schedule spans different scopes."""
from collections import defaultdict
from decimal import Decimal as D
import re
from studio.rows import expanded_rows
from ten.checks import num,fmt
from twelve.analysis import fact

def regional(rows):
    h=rows[0]
    if len(rows)<5 or h[0] not in ('地区','区域','行政区','点位','站点','分区') or h[1] not in ('年份','年度'):return
    sub=rows[1] if h[1]==rows[1][1] else None
    parent=''
    for j,v in enumerate(h[2:],2):
        if v!='同左':parent=v
        if not parent or not sub or sub[j] in ('同左',parent,''):continue
        by=defaultdict(list)
        for i,r in enumerate(rows,1):
            if r[0] and re.fullmatch(r'(19|20)\d\d年?',r[1]) and num(r[j]):
                by[r[0]].append((D(r[j]),i,r[1]))
        if len(by)<2:continue
        for obj,data in by.items():
            if len(data)<2 or len({y for a,i,y in data})!=len(data):continue
            lo,hi=min(data),max(data)
            if lo[0]!=hi[0]:
                yield obj,parent,sub[j],j+1,data

def scopes(rows):
    for obj,metric,field,j,data in regional(rows):
        lo,hi=min(data),max(data)
        msg=f'{obj}的{metric}中，{field}在列有数值的{len(data)}个年份内，最低值为{fmt(lo[0])}（{lo[2]}），最高值为{fmt(hi[0])}（{hi[2]}）。'
        yield fact('按地区与二级表头分列',msg,[i for a,i,y in data],[1,2,j])
    h=rows[0]
    if len(h)<3 or h[1] not in ('名称','监测点位','保护目标','监测对象'):return
    by=defaultdict(list)
    for j,field in enumerate(h):
        if not re.search('频次|措施|频率',field):continue
        for i,r in enumerate(rows[1:],2):
            if not r[1] or r[1]=='同左' or len(r[1])>28:continue
            matches=re.findall(r'每(?:年|月|日|周|季|季度)\d+次',r[j])
            if len(matches)==1:by[matches[0]].append((i,j+1,r[1]))
    if len(by)<2 or len(by)>6:return
    msg='按监测安排分别核对，'+'，'.join('、'.join(obj for i,j,obj in entries)+'为'+freq for freq,entries in by.items())+'。各项频次以相应作业阶段为限，不能将同一频次套用于全部对象。'
    refs=[v for items in by.values()for v in items]
    if len(msg)<=340:yield fact('分对象核查监测频次',msg,[i for i,j,obj in refs],[2,*[j for i,j,obj in refs]])

def check_panel(n,idx,stats,log):
    if len(n['ids'])!=1 or n['level']!=3:return
    key=n['ids'][0]
    if idx[key]['kind']!='table':return
    rows=expanded_rows(idx[key])
    fields=[(j,h)for j,h in enumerate(rows[0]) if re.search('设施|设备|工具|装置',h)]
    periods=any(a['method']=='分对象核查监测频次'for a in stats[key])
    ranges=list(regional(rows))
    from atlas.claims import sentences
    revised=[]
    for paragraph in n['body']:
        kept=[]
        obj=None
        for line in sentences(paragraph):
            why=''
            if periods and re.search(r'每.{1,5}次或每.{1,5}次',line):
                why='合并的频次没有对应到各对象，按分项复核记录分别列明'
            if re.search(r'(?:各|所有|全部).{0,14}均(?:有|设|配|采)',line):
                for j,h in fields:
                    if h in line and any(r[0] and not r[j]for r in rows[1:]):
                        why='至少一项未提供对应设备记录，不能认定全部配备'
            regions={v[0]for v in ranges if v[0] in line}
            if regions:obj=next(iter(regions)) if len(regions)==1 else None
            for reg,metric,sub,j,data in ranges:
                if reg!=obj:continue
                name=re.split('[（(]',metric)[0]
                match=re.search(re.escape(name)+r'(?:在|介于|稳定在)(\d+(?:\.\d+)?)[～~至](\d+(?:\.\d+)?)',line)
                if not match:continue
                low,high=map(D,match.groups())
                if any(low in {a for a,i,y in other} and high in {a for a,i,y in other}
                       for loc,col,_,_,other in ranges if loc==reg and col==metric):continue
                if low in {a for a,i,y in data} and high not in {a for a,i,y in data}:
                    why='区间端点没有同时匹配该地区同一列的原始值'
            if why:log.append(dict(code=n['code'],reason=why,line=line))
            else:kept.append(line)
        if kept:revised.append(''.join(kept))
    n['body']=revised
