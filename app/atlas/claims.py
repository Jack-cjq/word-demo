"""Shared checks for numeric scope, source attribution and unsupported claims."""
import re,unicodedata
from decimal import Decimal

def numbers(s):
    return {Decimal(v) for v in re.findall(r'\d+(?:\.\d+)?',unicodedata.normalize('NFKC',s))}

def sentences(text):
    return [a.strip() for a in re.split(r'(?<=[。！？])|\n',text) if a.strip()]

def reason(s,allowed):
    if re.search(r'\d{9,}|联系人|联系电话|电话为|手机号码',s):return '联系方式'
    if re.search(r'<think>|^\s*(?:[-#*>]|以下是|好的|作为AI|根据您)|【原始|本批次?证据|本批数据|本批资料|作为语言模型|原始记录第|任务要求',s):return '编写提示残留'
    if re.search('已(?:完成|获得|全面|通过|顺利|达到验收|审批|验收|取得|实现|落实)|批准建设|工程.{0,6}(?:环境可行|具备可行性)|判定为[一二三]级|评价等级.{0,4}[一二三]级|项目.{0,6}可行|项目具备|完全达标|全部达标|均(?:符合|达到|满足).{0,9}标准|均达标|不会产生|完全消除|必然导致|百分之百',s):return '审批、实际状态或绝对化结论'
    if re.search('未提供|现有资料.*(?:缺乏|缺失|无法)|资料中缺少|并未给出|缺乏.{1,18}数据|尚无.{1,8}资料|没有提供|未披露',s):return '单表不能判定全项目缺项'
    if numbers(s)-allowed:return '数字未在相关资料中匹配'
    if len(s)>470:return '异常句长'
    return ''

def amounts(text):
    text=unicodedata.normalize('NFKC',text.replace('−','-'))
    return {Decimal(s) for s in re.findall(r'(?<!\d)[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?',text)}

def terms(text):
    return {part[i:i+2] for part in re.findall('[一-龥]{2,}',text) for i in range(len(part)-1)}

DANGER=[
 ('未经核实的确定性判断',r'不存在.{0,7}(风险|影响|阻隔)|可完全|全部满足|必然|保证.{0,8}安全|不触及.{0,8}边界|不会对|能够消除|不构成威胁|可判定.{0,5}达标|完全可控|总体可行|已取得|实际已|均未造成|确定无|未波及取水口|影响已消失|不会改变|不会恶化|不影响取水'),
 ('跨对象或因果关系需复核',r'产卵场.{0,18}(绿化|恢复植被)|绿化.{0,10}产卵场|生境可逆|决定性因素|根本原因|主要归因于|唯一原因|不存在显著差异|显著正相关|显著负相关|呈显著|上水.{1,14}意味着|更好地避让|既能满足.{0,20}又能减少|可直接推断|可直接判定'),
 ('计划、调查与实施状态混用',r'已得到有效|已全面|已按要求|已取得|已完成|已通过|已恢复|已投入使用|已落实|已公示|无反对意见|公众均|已发放|已获得|已开展|已建成'),
 ('行文或内部提示残留',r'按题目|按要求写|原始表格|所给材料|原始记录第|本文将|本次任务|^【|^#|由此可见|[Tt]\d{3}\b|原表未|从数据可见|本批次|专业总工|按照提示|跨表复算：|审定口径：')]
def risky(t):
    return next((label for label,pattern in DANGER if re.search(pattern,t)),'')

def misplaced(s,tables):
    """A year and distinctive quantity in disjoint tables need an explicit link."""
    years=re.findall(r'(?<!\d)((?:19|20)\d{2})年',s)
    if len(years)!=1 or len(tables)<2 or re.search(r'对比|比较|分别|同期|相比|年?至\d{4}|水平年|较上|较前|不同年',s):return False
    year=Decimal(years[0])
    if not any(year in values for k,x,values in tables):return False
    for value in numbers(s)-{year}:
        if value<10 or (value<100 and value==int(value)):continue
        matches=[values for k,x,values in tables if value in values]
        if matches and all(year not in values for values in matches):return True
    return False
