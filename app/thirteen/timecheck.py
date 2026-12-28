"""Review ties and distinguish arrival times from operational response windows."""
from decimal import Decimal as D
from collections import defaultdict
import re
from ten.checks import num
from twelve.analysis import fact

def tied_peaks(rows,items):
    for v in items:
        if v['method']!='按作业对象定位浓度与面积峰值':continue
        cols=[j for j,s in enumerate(rows[0]) if '最大浓度'in s]
        area=[j for j,s in enumerate(rows[1]) if '面积'in s]
        if len(cols)!=1 or len(area)!=1:continue
        ticks=[]
        for j in cols+area:
            seq=[(D(rows[i-1][j]),i)for i in v['rows']if num(rows[i-1][j])]
            if len(seq)<2:break
            top=max(seq)[0]
            ticks.append([i for x,i in seq if x==top])
        if len(ticks)!=2 or all(len(seq)==1 for seq in ticks):continue
        if '并列时刻' in v['text']:continue
        parts=[]
        for label,seq in zip(('浓度','面积'),ticks):
            if len(seq)>1:parts.append(label+'峰值的并列时刻为'+'、'.join(rows[i-1][0] for i in seq))
        v['text']+='；'.join(parts)+'。列示时刻之间的连续过程仍需核对，不能将采样间隔当作峰值持续时间。'

def minutes(s):
    match=re.fullmatch(r'(?:(\d+)h)?(?:(\d+)min)?',s.strip(),re.I)
    if match and any(match.groups()):return int(match[1]or 0)*60+int(match[2]or 0)

def windows(rows):
    if '时间轨迹' not in rows[0] or '影响情况' not in rows[0]:return
    t=rows[0].index('时间轨迹')
    v=rows[0].index('影响情况')
    by=defaultdict(list)
    for i,r in enumerate(rows[1:],2):
        stamp=minutes(r[t])
        if not r[0] or stamp is None or not re.search('(?:到达|抵达|达到)',r[v]):continue
        if re.search('未|不|难以|若|预计不会',r[v]):continue
        by[r[0]].append((stamp,i))
    for key,items in by.items():
        if len(items)<2:continue
        a,i=min(items)
        b,j=max(items)
        if a==b:continue
        text=f'{key}按同一轨迹列示的{rows[i-1][t]}和{rows[j-1][t]}两个到达时刻折算，分别为起算后{a}分钟和{b}分钟，相隔{b-a}分钟。'
        text+='该时差不等于可用处置时间。应分别以各对象的到达时刻为参照，核对发现、通报、调运及现场布设所需时间，不宜等前一处受影响后再通知下一处。'
        yield fact('同轨迹到达时差与响应约束',text,[i,j],[1,t+1,v+1])
