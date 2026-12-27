"""Fetch independently from generation. Keep raw external content out of instructions."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from urllib.request import Request,build_opener
from urllib.parse import urljoin,urlparse
from datetime import date,datetime,timezone
from hashlib import sha256
import re,time,json
from lxml import html
from settings import check
from atlas.sources import CARDS,STANDARDS,EXTRA,INDEXES,DIRECTORIES,query,Direct,compact
from atlas.standards import exclusion
from studio.store import save,read
from ten.catalog import TOPICS,PROFILES

SOURCES=[
 ('air','2018-12-01','生态环境部','环境影响评价技术导则 大气环境','HJ 2.2—2018','实施日，发布公告',
 'https://www.mee.gov.cn/xxgk2018/xxgk/xxgk01/201808/t20180807_629600.html',
 ['2018年12月1日','HJ2.2-2018'],'大气环境影响评价需要区分排放源参数、环境质量背景和预测情景。',''),
 ('sound','2022-07-01','生态环境部','环境影响评价技术导则 声环境','HJ 2.4—2021','实施日，发布公告',
 'https://www.mee.gov.cn/xxgk2018/xxgk/xxgk01/202203/t20220323_972353.html',
 ['2022年7月1日','声环境'],'声环境评价应分别核查预测条件、敏感对象与降噪方案。',''),
 ('grid','2021-03-01','生态环境部','环境影响评价技术导则 输变电','HJ 24—2020','实施日，技术导则',
 'https://www.mee.gov.cn/ywgz/fgbz/bz/bzwb/hxxhj/xgjcffbz/202012/t20201218_813935.shtml',
 ['2021-03-01','HJ24'],'输变电设施应单独核查工程范围、环境敏感目标及相应评价方法。',''),
 ('pv','2023-04-03','自然资源部办公厅等','关于支持光伏发电产业发展规范用地管理有关工作的通知','自然资办发〔2023〕12号','网页发布日期，方阵与配套设施用地',
 'https://app.www.gov.cn/govdata/gov/202304/03/498835/article.html',
 ['光伏方阵用地','配套设施','耕地'],'光伏方阵与配套设施应分开核对用地性质、范围和管理要求。','')]
REGIONS={'湖北':'https://sthjt.hubei.gov.cn/','湖南':'https://sthjt.hunan.gov.cn/sthjt/xxgk/zcfg/',
'贵州':'https://sthj.guizhou.gov.cn/zwgk/zcwj/','江苏':'https://sthjt.jiangsu.gov.cn/',
'山东':'https://sthj.shandong.gov.cn/zwgk/zcwj/','河北':'https://hbepb.hebei.gov.cn/','安徽':'https://sthjt.ah.gov.cn/'}
def selected(p):
    context=' '.join([p['name'],p['brief']]+[x['title']for x in p['items']])
    kinds={p['profile'],*p['related']}
    keys={'general','public','reg','risk','eco11','eco22'}
    if re.search('水质|地表水|水库|航道|排水|废水|河流|污水',context):keys.add('wat')
    if 'road'in kinds:keys.add('road')
    if 'reservoir'in kinds:keys.add('dam')
    if 'solar'in kinds:keys.add('pv')
    if re.search('电磁|升压站|输变电|输电线路',context):keys.add('grid')
    if re.search('噪声|声环境|交通量',context):keys.add('sound')
    if re.search('废气|大气|排气筒|空气质量',context):keys.add('air')
    if kinds&{'channel','port'}:
        if re.search('长江|西江',context):keys.add('inland')
        if '长江'in context:keys.update(['river','law','green'])
        if '湖北'in p['locations']:keys.add('hubei')
    choices=[]
    for c in CARDS+STANDARDS+EXTRA+SOURCES:
        if c[0] not in keys:continue
        # A local example inside a policy must not become another site's evidence.
        if c[0] in ('river','hubei') and not re.search(c[9],context):
            summary='核对所属水运规划的时段、航道范围和建设任务，列举的其他工程不作为本项目依据。'
            c=(*c[:8],summary,'')
        choices.append(c)
    return choices

def get(url):
    # All targets originate in the curated registry below, no user URL or project name is sent.
    check(url.startswith('https://') and urlparse(url).hostname.endswith('.gov.cn'),'仅核验政府站点')
    with build_opener(Direct).open(Request(url,headers={'User-Agent':'Lanxi/1.0'}),timeout=10)as r:
        raw=r.read(2500001)
        check(200<len(raw)<=2500000 and r.headers.get_content_type()=='text/html','页面超出限制或非正文')
    doc=html.fromstring(raw.decode('utf-8-sig'),parser=html.HTMLParser(no_network=True))
    for el in doc.xpath('//script|//style|//noscript'):el.drop_tree()
    return doc

def verify(c):
    key,day,agency,name,number,place,url,anchors,meaning,_=c
    doc=get(url)
    text=compact(doc.text_content())
    check(compact(name) in text and all(compact(a)in text for a in anchors),'标题或内容锚点未匹配')
    paragraphs=list(dict.fromkeys(' '.join(e.text_content().split()) for e in doc.xpath('//p|//h1|//h2|//li') if len(e.text_content().strip())>12))
    return dict(id=key,name=name,date=day,agency=agency,number=number,place=place,url=url,anchors=anchors,
        meaning=meaning,sha=sha256(text.encode()).hexdigest(),paragraphs=paragraphs)

def directory(url,terms,cutoff):
    found={}
    for a in get(url).xpath('//a[@href]'):
        target=urljoin(url,a.get('href'))
        if not target.startswith('https://') or urlparse(target).netloc!=urlparse(url).netloc:continue
        text=' '.join(a.text_content().split())
        hits=[w for w in terms if w in text]
        if not hits or not 6<=len(text)<175:continue
        m=re.search(r'/(?:t)?(20\d{6})[_/.]',target)
        day=date.fromisoformat(m[1]).isoformat() if m else ''
        found[target]=dict(name=text,url=target,terms=hits,date=day,status='晚于截止日'if day and day>cutoff else '待核原文')
    return list(found.values())

def scan(p):
    day=p['cutoff']
    check(date.fromisoformat(day)<=date.today(),'截止日不能晚于今天')
    terms=list(dict.fromkeys([p['industry'],*p['actions'],*p['locations'],*PROFILES[p['profile']]['assets'],'环境影响','生态','污染','公众参与','风险']))
    result=dict(checked=datetime.now(timezone.utc).isoformat(),terms=terms,cutoff=day,sources=[],leads=[],errors=[],excluded=[],requests=[])
    pages=INDEXES[:1]+DIRECTORIES+[(v+'省生态环境部门',REGIONS[v]) for v in p['locations'] if v in REGIONS]
    if '长江'in p['name']+p['brief']:pages+=INDEXES[1:]
    with ThreadPoolExecutor(6)as pool:
        jobs={}
        for c in selected(p):
            why=exclusion(c[0],c[1],day)
            if why:result['excluded'].append(dict(name=c[3],reason=why));continue
            jobs[pool.submit(query,verify,c)]=(c[3],c[6])
        for label,url in pages:jobs[pool.submit(query,directory,url,terms,day)]=(label,url)
        for job,(name,url)in jobs.items():
            try:obj,retried=job.result()
            except (OSError,ValueError,UnicodeError,html.etree.ParserError)as e:
                result['errors'].append(dict(name=name,url=url,error=str(e)[:160]));continue
            result['requests'].append(dict(name=name,url=url,retried=retried))
            if isinstance(obj,list):result['leads']+=obj
            else:result['sources'].append(obj)
    return result

def prepare(f,p):
    if (f/'research.json').is_file():return read(f,'research')
    info=scan(p)
    save(f,'online',info)
    check(info['sources'],'未取得通过核验的政策，请检查网络并重试')
    from ten.knowledge import retrieve
    dossier=retrieve(f,p,info)
    save(f,'research',dossier)
    return dossier
