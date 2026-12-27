"""Remove drafting instructions and unsupported inferences before final citation matching."""
import re
from decimal import Decimal
from atlas.claims import sentences
from eleven.paired import paired_rows,scope_issue

REJECT = (
    (r'直接决定了?.{0,14}可行性|(?:数量|产出量|规模|设备总数|库存量).{0,32}(?:暴露|发生)概率(?:相对)?更[高低]', '单项规模或数量不能直接证明可行性或事件概率'),
    (r'均自洽，无需修正|回用.{0,40}(?:停用|停运|中断|失效).{0,40}(?:全部外排|外排.{0,16}将(?:增|上升|发生|达到))', '算术关系不能直接证明工程无需校核或中断后的实际去向'),
    (r'(?:[QM][值\s]*[＜<>＞=]|物质存量|燃油存量).{0,38}(?:高风险|低风险|潜势为|概率[高低])|(?:判定|认定)为低风险|风险潜势判定需区分.{0,22}功能区', '不能由单个比值、存量或功能区直接给出风险等级或事故概率'),
    (r'(?<!是否)避免了.{0,38}(?:影响|萎缩)|(?:验证了|证实了).{0,24}(?:改善作用|可靠性)', '工程成效和模型可靠性须由独立资料验证'),
    (r'占比(?:上升|下降|减少|增加)\s*\d+(?:\.\d+)?[%％]', '须先区分相对增减率和百分点差'),
    (r'(?:Q值|M值|[QM][<＜=]|物质存量).{0,30}(?:定为.{0,4}风险|属.{0,6}风险等级|事故源强潜力|应升级应急响应)', '单项指标不足以推出风险性质、事故源强或处置等级'),
    (r'符合市场常规|定额.{0,60}导致.{0,12}投入不足|(?:“一刀切”|完全脱节|逻辑断层)', '缺少独立的比价、预算或因果依据'),
    (r'等\d+项.{0,48}(?:月份|时段|日期)(?:字段)?均为空白', '计划表行数不能作为工程项数，空白无法还原图形进度'),
    (r'以验证.{0,40}无实质影响|则判定失效[。！]?$|^若无工程，为何', '没有明确的判别条件或验证对象'),
    (r'需验证.{0,60}是否超过.{1,20}栖息地环境质量标准', '须核对标准名称和适用受体'),
)
LEAD = re.compile(r'^(?:二者|两处材料|两者)(?:不能|不可|无法)(?:相互)?互代(?:的环节在于)?[：，](?:因为)?')
GAP = re.compile(r'^(?:二者|两者)?(?:因果|执行)?断点在于[：，]?')
TEST = re.compile(r'^(?:应补(?:充)?(?:的)?检验(?:是|为)?|独立验证方法为)[：，]?')
PAIR = re.compile(r'(?:从|由)(\d+(?:\.\d+)?)(个|条|处|台|座|套|辆|艘|项|根|家|组|人|件)(?:、[^。，；]{1,16}?)?(减至|增至|下降至|上升至)(\d+(?:\.\d+)?)\2')


def direction_issue(s):
    for a,unit,verb,b in PAIR.findall(s):
        delta = Decimal(b) - Decimal(a)
        if delta == 0 or (delta > 0) != (verb in ('增至','上升至')):
            return '数量变化方向与列值不一致，数量和规模应分别比较'
    return ''


def edit(line):
    s = LEAD.sub('', line)
    s = re.sub(r'^(?:时间|空间)维度上，', '', s)
    s = re.sub(r'^然而，表中从.+?所有月份字段均为空白，', '进度表的月份栏为空，', s)
    s = s.replace('该字段约束为','该项按').replace('该项按线性转换关系，','该项按线性关系折算，')
    s = re.sub(r'^二者在因果和执行上存在断点：', '', s)
    if GAP.match(s):
        s = GAP.sub('', s)
        if s.startswith('未明确'):
            s = '尚需核实' + s[3:]
        elif '是否' in s and not re.search('未|核查|核实|应当|需', s):
            s = '还需核实' + s
    if TEST.match(s):
        s = TEST.sub('', s)
        s = ('宜' if s.startswith(('确认','对比','核实','复核','现场','监测','核查','调查','对照')) else '需补充') + s
    if s.startswith('核心矛盾在于'):
        s = s.removeprefix('核心矛盾在于').lstrip('，：')
        if not re.search(r'可能|若|存在|而|但|并存|导致|[，；]', s):
            s = '需重点核实' + s
    s = re.sub(r'^(?:此|该)字段(?=界定|区分|规定|依据)', '上述规定' if '标准' in s or '限值' in s else '上述资料', s)
    s = re.sub('字段(?=仅|明确|反映|均为)', '', s)
    return s


DESIGN = re.compile(r'(?:[一二三四五六七八九十\d]+(?:车道|跨桥|条生产线|条输电线路|台机组|回线路|级处理|台变压器)|硬路肩|应急车道|双回路|单回路|基坑支护|封闭原通道|临时封闭|旁路排放|事故池容积)')
COMPLIANT = re.compile(r'(?:即可|即|已|能够|足以|完全|理论上|可以|宽度|容量|规模)满足[^，。；]{0,30}(?:标准|规范|需求|要求|限值)|保障了.{0,12}畅通')


def unsupported_design(s, context):
    for name in re.findall(r'(?:地处|依托|位于|坐落于)([\u4e00-\u9fff]{1,7}?[江河湖])(?:上游|下游|中游|干流|流域)',s):
        if context and name not in context:return '所在水系未在资料中定位'
    if re.search(r'是否|能否|如需|尚需核实|若采用|建议采用|不能确认', s):
        return ''
    if COMPLIANT.search(s):
        return '仅凭局部参数无法确定符合性'
    if context:
        for period,indicator in re.findall(r'(昼间|夜间)([\u4e00-\u9fff]{1,7}?(?:比例|占比|比重))', s):
            if indicator in context and period+indicator not in context and '导致' in s:
                return '没有分时段比例依据，不能据此归因'
        unknown = next((m for m in DESIGN.findall(s) if m not in context), '')
        if unknown:
            return '设计配置未在项目资料中定位 · ' + unknown
    return ''


def proofread(r, p=None):
    context = re.sub(r'\s+', '', p['name']+p['brief']+str(p['items'])) if p else ''
    paired={x['id']:x for x in p['items'] if any(paired_rows(x))} if p else {}
    replacements = {}
    changes = []
    for node in r['nodes']:
        if node['proof'] or node.get('edited'):
            continue
        result = []
        rows=[paired[k] for k in node.get('ids',[]) if k in paired]
        for para in node['body']:
            lines = []
            for line in sentences(para):
                revision = edit(line)
                issue = direction_issue(revision) or unsupported_design(revision, context) or scope_issue(revision,rows)
                if not issue:issue = next((why for pattern, why in REJECT if re.search(pattern, revision)), '')
                if issue or not revision.strip('。！？'):
                    r['veto'].append(dict(code=node['code'], line=line, reason=issue or '仅含写作提示'))
                    continue
                if not result and not lines and rows and revision.startswith('这种') and not para.startswith('这种'):
                    revision = revision[2:]
                if line != revision:
                    changes.append(dict(code=node['code'], before=line, after=revision))
                    replacements[line] = revision
                lines.append(revision)
            if lines:
                result.append(''.join(lines))
        node['body'] = result
    for item in r['repairs']:
        if item['accepted']:
            body = ''.join(replacements.get(s, s) for s in sentences(item['body']))
            if item['body'] != body:
                item['original'] = item['body']
                item['body'] = body
    r['copyedits'] = changes
