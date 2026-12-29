"""Render reviewed nodes in reading order with all their linked source exhibits."""
from io import BytesIO
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.enum.section import WD_SECTION_START
from studio.word import newdoc,paper,para,body,run,heading,WP,cover
from studio.visuals import table,image,chart,widths
from studio.store import read
from ten.references import annotated

def document(folder,p,r):
    doc=newdoc()
    nodes=[dict(v,code=v.get('display',v['code'])) for v in r['nodes']]
    idx={x['id']:x for x in p['items']}
    toc=[v for v in nodes if v['level']<=2]
    note=f"政策检索基准日为{p['cutoff']}。采用经公开页面核对的文件{len(r['research']['sources'])}份。适用范围、效力及地方要求须另行核实。全文按工程活动和实际资料组织，政策出处、复算过程及审查记录见配套工作台。"
    if p.get('edition') in (11,12,13,14,15):
        note+='正文由原始资料归纳改写（paraphrase）。表格与图件按上传资料保留，跨章对照须结合原始工况复核。'
    cover(doc,{**p,'brief':note},toc)
    wide=False
    num=0
    def orient(value):
        nonlocal wide
        if wide!=value:
            sec=doc.add_section(WD_SECTION_START.NEW_PAGE)
            sec.different_first_page_header_footer=False
            paper(sec,value)
            wide=value
    for node in nodes:
        fresh=wide
        orient(False)
        if node['level']==1:
            chapter=node['code']
            tables=figures=0
        heading(doc,{**node,'title':'　'+node['title'] if node['title'][:1].isdigit() else node['title']},node['level']==1 and not fresh)
        paragraphs=annotated(node)
        for block in ([node['preface']] if 'preface' in node else [])+paragraphs:
            for line in block.splitlines():
                if line.strip():body(doc,line.strip())
        for key in node['assets']:
            x=idx[key]
            if x['kind']=='table':
                tables+=1
                land,ww=widths(x)
                orient(land)
                line=para(doc,Align.CENTER,19)
                line.paragraph_format.keep_with_next=True
                line.paragraph_format.space_before=Pt(7)
                run(line,f'表{chapter}-{tables}　'+x['title'],'黑体',11)
                table(doc,x,ww)
            else:
                orient(False)
                figures+=1
                if x['kind']=='image':image(doc,folder,x)
                else:
                    num+=1
                    chart(doc,x,num)
                line=para(doc,Align.CENTER,19)
                line.paragraph_format.keep_together=True
                run(line,f'图{chapter}-{figures}　'+x['title'],'黑体',11)
    for i,e in enumerate(doc._element.body.iter(WP+'docPr'),1):e.set('id',str(i))
    pagefile=folder/f"pages-{r['revision']}.json"
    if pagefile.exists():
        pages=read(folder,pagefile.stem)
        entries=doc._element.body.xpath('.//w:p[w:r/w:instrText[contains(.,"PAGEREF")]]')
        if len(pages)!=len(entries):raise ValueError('页码与目录不匹配')
        for e,page in zip(entries,pages):e.xpath('.//w:t')[-1].text=str(page)
    out=BytesIO()
    doc.save(out)
    return out.getvalue()
