"""Word styles, bookmarks, page fields and the engineering report cover."""
import re
from collections import Counter
from io import BytesIO
from lxml import etree as E
from docx import Document
from docx.shared import Pt,Mm,RGBColor
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement as OX
from docx.oxml.ns import qn

W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
WP='{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}'
C='http://schemas.openxmlformats.org/drawingml/2006/chart'

def prop(el, name, **attrs):
    e=el.find(W+name)
    if e is None:
        e=E.SubElement(el,W+name)
    for k,v in attrs.items():
        e.set(W+k,str(v))
    return e

def save(book):
    f = BytesIO()
    book.save(f)
    return f.getvalue()

def style(font,face,size,strong=False):
    font.name=face
    font.size=Pt(size)
    font.bold=strong
    font.italic=False
    font.color.rgb=RGBColor.from_string('000000')
    rp=font._element.get_or_add_rPr()
    fonts=rp.find(qn('w:rFonts'))
    for a in list(fonts.attrib):
        if 'theme' in a.lower():
            del fonts.attrib[a]
    fonts.set(qn('w:eastAsia'),face)


def run(p,text,face='仿宋',size=16,strong=False):
    r=p.add_run(text)
    style(r.font,face,size,strong)
    return r


def para(doc,align=Align.JUSTIFY,space=28.9,indent=0):
    p=doc.add_paragraph()
    p.alignment=align
    f=p.paragraph_format
    f.line_spacing=Pt(space)
    f.first_line_indent=Pt(indent)
    f.space_before=f.space_after=Pt(0)
    f.widow_control=True
    return p


def field(p,instr,shown):
    def tag(k,**attrs):
        t=OX('w:'+k)
        for name,value in attrs.items():
            t.set(W+name,value)
        p.add_run()._r.append(t)
        return t
    tag('fldChar',fldCharType='begin')
    it=tag('instrText')
    it.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
    it.text=' '+instr+' '
    tag('fldChar',fldCharType='separate')
    run(p,shown,'宋体',14)
    tag('fldChar',fldCharType='end')


def paper(sec,wide):
    sec.orientation=WD_ORIENT.LANDSCAPE if wide else WD_ORIENT.PORTRAIT
    sec.page_width,sec.page_height=(Mm(297),Mm(210)) if wide else (Mm(210),Mm(297))
    sec.top_margin=Mm(28 if wide else 37)
    sec.bottom_margin=Mm(26 if wide else 35)
    sec.left_margin=Mm(37 if wide else 28)
    sec.right_margin=Mm(35 if wide else 26)
    sec.footer_distance=Mm(14 if wide else 22)
    sec.header_distance=Mm(12)
    prop(sec._sectPr,'docGrid',type='default',linePitch=578)


def newdoc():
    doc=Document()
    sec=doc.sections[0]
    paper(sec,False)
    doc.settings.odd_and_even_pages_header_footer=True
    sec.different_first_page_header_footer=True
    for footer,right in [(sec.footer,True),(sec.even_page_footer,False)]:
        p=footer.paragraphs[0]
        p.alignment=Align.RIGHT if right else Align.LEFT
        f=p.paragraph_format
        f.first_line_indent=Pt(0)
        f.space_after=f.space_before=Pt(0)
        f.line_spacing=Pt(17)
        if right:
            f.right_indent=Pt(14)
        else:
            f.left_indent=Pt(14)
        run(p,'— ','宋体',14)
        field(p,'PAGE','1')
        run(p,' —','宋体',14)
    normal=doc.styles['Normal']
    style(normal.font,'仿宋',16)
    f=normal.paragraph_format
    f.space_after=f.space_before=Pt(0)
    f.line_spacing=1
    for k,face in enumerate(['黑体','楷体','仿宋','仿宋'],1):
        s=doc.styles['Heading '+str(k)]
        style(s.font,face,16,k>=3)
        f=s.paragraph_format
        f.keep_with_next=True
        f.keep_together=True
        f.line_spacing=Pt(28.9)
        f.space_before=f.space_after=Pt(0)
        f.first_line_indent=Pt(0 if k==1 else 32)
        f.alignment=Align.CENTER if k==1 else Align.LEFT
    return doc


def title(n):
    rest=re.sub(r'^[0-9.]+\s*','',n['title']).strip()
    if n['code']=='0':
        return '概　述'
    return n['code']+'　'+rest

def body(doc,s):
    p=para(doc,indent=32)
    for i,part in enumerate(re.split(r'(?<=PM)(10|2\.5)',s)):
        if part:
            r=run(p,part)
            if i%2:
                r.font.subscript=True
            prop(r._r.get_or_add_rPr(),'spacing',val=-4)


def heading(doc,n,breakbefore):
    p=doc.add_heading(title(n),level=n['level'])
    p.paragraph_format.page_break_before=breakbefore
    a=OX('w:bookmarkStart')
    a.set(W+'id',n['uid'])
    a.set(W+'name','H'+n['uid'])
    p._p.insert(1,a)
    b=OX('w:bookmarkEnd')
    b.set(W+'id',n['uid'])
    p._p.append(b)

def cover(doc,p,toc):
    def center(text,size,face,space=0,page=False):
        line=para(doc,Align.CENTER,38)
        line.paragraph_format.space_before=Pt(space)
        line.paragraph_format.page_break_before=page
        run(line,text,face,size)
    center(p['name'],22,'华文中宋',130)
    center('环境影响报告书',24,'华文中宋',12)
    center('（技术审阅稿）',16,'楷体',6)
    center('工程资料汇编与分析',16,'仿宋',144)
    center('供技术核对使用',16,'仿宋')
    center('编制说明',22,'华文中宋',page=True)
    if p['brief']:body(doc,p['brief'])
    totals=Counter(x['kind'] for x in p['items'])
    count=sum(len(x['grid']) for x in p['items'] if x['kind']=='table')
    body(doc,f"本稿据项目说明、{totals['table']}张数据表（含表头共{count}行）、{totals['image']}份图片和{totals['chart']}组图表数据编制。资料按主题分章，图表重新编号。正文由本地模型编写，部分数据按表内关系复算，均属整理改写（paraphrase）。")
    body(doc,'工程设计、环境监测和预测成果采用提交资料所列口径。图片仅供图示，未从图像估算监测值。图表序列中的空白按缺测处理。不同来源的统计口径和数值如有差异，应调阅原始记录核实。')
    body(doc,'本稿未独立开展现场调查、模型率定和预测。有关规划符合性、保护区边界、公众参与、审批及验收情况，应以经核实的专项材料为准。章节内容及综合评价须经专业审查后使用。')
    for j,x in enumerate(toc):
        if j%21==0:center('目　录' if not j else '目录（续）',22,'华文中宋',page=True)
        line=para(doc,Align.LEFT,25)
        line.paragraph_format.tab_stops.add_tab_stop(Mm(154),WD_TAB_ALIGNMENT.RIGHT,WD_TAB_LEADER.DOTS)
        line.paragraph_format.left_indent=Pt(14 if x['level']==2 else 0)
        run(line,x['code']+'　'+x['title']+'\t','黑体' if x['level']==1 else '仿宋',14)
        field(line,'PAGEREF H'+x['uid']+' \\h','—')
