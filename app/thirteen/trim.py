"""Only suppress duplicate observations on the same table. Protect unique caveats."""
from difflib import SequenceMatcher
from decimal import Decimal
import re
from atlas.claims import sentences,amounts

PAIR=re.compile(
    r'(?<![\d.负~～至—\-])(?P<a>[+-]?\d+(?:\.\d+)?)\s*'
    r'(?P<unit>mg/L|µg/L|ind/L|g/m2|mg/kg|dB(?:\(A\))?|%|℃|万吨|万立方米|吨|米|km|m|ha)'
    r'[，, ]*(?:明显|显著|略微|略|远|稍)?(?P<op>高于|低于|大于|小于)'
    r'(?:(?:19|20)\d{2}年)?(?:\d{1,2}(?:[-～至]\d{1,2})?月)?(?:的|同期的)?'
    r'(?P<b>[+-]?\d+(?:\.\d+)?)\s*(?P=unit)(?![a-zA-Z/²³]|的?比例|的?占比)',re.I)

def duplicated(line,proof):
    if len(line)<12:return False
    if line in proof:return True
    if not amounts(line) or re.search('若|应|建议|须|条件|不能|不宜|但|可能|待核',line):return False
    def norm(v):return re.sub(r'[\s，。、；：%（）]','',v)
    for text in proof:
        if amounts(text)!=amounts(line):continue
        if SequenceMatcher(None,norm(text),norm(line),autojunk=False).ratio()>.82:return True
    return False

def limit_claim(line):
    for m in PAIR.finditer(line):
        a,b=Decimal(m['a']),Decimal(m['b'])
        if not (a>b if m['op'] in ('高于','大于') else a<b):
            return '同单位比较方向与原值相反或数值相等'
    if re.search(r'(?:Sij|评价指数|标准指数).{0,32}(?:说明|表明|反映).{0,25}波动',line,re.I):
        return '单次指数不能推断点内波动'
    if re.search(r'显示.{0,10}富营养化特征|直接证明.{0,14}污染程度',line):
        return '单项观测不足以认定综合状态'
    if re.search('直接降低了|直接减少了|直接消除了|有效避免了',line):
        return '由布置或规模变化直接推定实际减缓成效'
    if re.search('说明.{0,8}旨在|表明.{0,8}旨在|说明设计意图|可见其目的是',line):
        return '从数值反推设计意图'
    if re.search('(?:表明|说明|可见).{0,8}(?:合计|总计).{0,6}包含.{0,12}(?:年度|年份|中间年)',line) and not re.search('可能|尚待|推测',line):
        return '差额不足以确认合计栏的权重或累计口径'
    if re.search('呈现?线性增长|呈现?线性下降|保持匀速',line) and not re.search('不能|未必|不宜|无法',line):
        return '未提供逐期拟合检验'
    return ''

def trim(p,r):
    from thirteen.scope import check_panel
    idx={x['id']:x for x in p['items']}
    for n in r['nodes']:
        if n['proof'] or n.get('edited'):continue
        check_panel(n,idx,r['stats'],r['veto'])
        clean=[]
        for para in n['body']:
            allowed=[]
            for line in sentences(para):
                why=limit_claim(line)
                if why:
                    r['veto'].append(dict(code=n['code'],line=line,reason=why))
                    continue
                # Retain supported observations but withhold an unsupported inferred cause.
                split=re.search('，(?:反映|说明|表明|显示)[^，。]{0,26}(?:贫营养|主导分布格局)',line)
                if split and amounts(line[:split.start()]) and not re.search('可能|尚需|有待',line[split.start():]):
                    r['veto'].append(dict(code=n['code'],line=line,reason='保留观测，成因或营养状态需独立佐证'))
                    line=line[:split.start()]+'。'
                allowed.append(line)
            if allowed:clean.append(''.join(allowed))
        n['body']=clean
        if len(n['ids'])!=1 or n['level']!=3:continue
        k=n['ids'][0]
        facts=r['stats'].get(k,[])
        if not facts:continue
        proof=[line for t in facts for line in sentences(t['text'])]
        body=[];removed=[]
        for para in n['body']:
            keep=[]
            for line in sentences(para):
                if duplicated(line,proof):removed.append(line)
                else:keep.append(line)
            if keep:body.append(''.join(keep))
        if body and removed and len(''.join(body))>=50:
            n['body']=body
            r['veto'].extend(dict(code=n['code'],line=line,reason='同表复算已给出相同观察')for line in removed)
