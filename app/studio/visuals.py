from io import BytesIO
from statistics import mean
from math import sqrt
from docx.shared import Mm,Pt
from docx.oxml import OxmlElement as OX,parse_xml
from docx.opc.part import Part
from docx.opc.packuri import PackURI
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from openpyxl import Workbook
from openpyxl.chart import LineChart,Reference,BarChart
from openpyxl.chart.data_source import AxDataSource,StrRef,StrData,StrVal,NumData,NumVal
from openpyxl.xml.functions import tostring
from openpyxl.utils import get_column_letter
from studio.word import C,save,prop,W,run,para

def widths(x):
    grid=x['grid']
    n=len(grid[0])
    skip={(b-1,a-1) for a,b,c,d in x['merges'] if c>a}
    weights=[]
    for j,col in enumerate(zip(*grid)):
        vals=[len(v) for i,v in enumerate(col) if (i,j) not in skip and v]
        need=max(vals,default=1)
        weights.append(2.8+sqrt(need)*.7+min(13,mean(vals or [1])**.65))
    wide=n>=9 or (n>=5 and sum(weights)>68)
    span=round((223 if wide else 155)*56.6929)
    reserve=min(520,span//(n*2))
    widths=[reserve+round((span-n*reserve)*v/sum(weights)) for v in weights]
    return wide,widths

def table(doc,x,ww):
    grid=x['grid']
    n=len(ww)
    m={}
    heads=1
    for a,b,c,d in x['merges']:
        if b==1 and d<=3:heads=max(heads,d)
        for i in range(b,d+1):
            m[i,a]=(c-a+1,('restart' if i==b else 'continue') if d>b else '')
    t=doc.add_table(rows=0,cols=n)
    t.autofit=False
    tp=t._tbl.tblPr
    prop(tp,'tblW',type='dxa',w=sum(ww))
    prop(tp,'jc',val='center')
    border=prop(tp,'tblBorders')
    for k in ['top','bottom','left','right','insideH','insideV']:
        prop(border,k,val='single',sz=7 if k in ('top','bottom') else 4,color='000000')
    pad=prop(tp,'tblCellMar')
    for k in ['top','bottom','left','right']:
        prop(pad,k,type='dxa',w=20 if n>15 else 44)
    for a,b in zip(t._tbl.tblGrid,ww):a.set(W+'w',str(b))
    size=15 if n>16 else 18 if n>8 else 20
    for i,row in enumerate(grid,1):
        tr=OX('w:tr')
        trp=prop(tr,'trPr')
        if i<=heads:prop(trp,'tblHeader')
        if max(map(len,row))<=90:prop(trp,'cantSplit')
        j=1
        while j<=n:
            span,merge=m.get((i,j),(1,''))
            v=row[j-1]
            tc=OX('w:tc')
            pr=prop(tc,'tcPr')
            prop(pr,'tcW',type='dxa',w=sum(ww[j-1:j-1+span]))
            if span>1:prop(pr,'gridSpan',val=span)
            if merge:prop(pr,'vMerge',val=merge)
            prop(pr,'vAlign',val='center')
            p=prop(tc,'p')
            pp=prop(p,'pPr')
            prop(pp,'widowControl',val=0)
            prop(pp,'wordWrap',val=0)
            prop(pp,'spacing',line=(size+9)*10,lineRule='atLeast',before=0,after=0)
            prop(pp,'jc',val='left' if len(v)>20 else 'center')
            r=prop(p,'r')
            rp=prop(r,'rPr')
            prop(rp,'rFonts',ascii='宋体',eastAsia='宋体',hAnsi='宋体')
            if i<=heads:prop(rp,'b')
            prop(rp,'sz',val=size)
            for k,s in enumerate(v.split('\n')):
                if k:r.append(OX('w:br'))
                text=OX('w:t')
                text.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
                text.text=s
                r.append(text)
            tr.append(tc)
            j+=span
        t._tbl.append(tr)

def image(doc,folder,x):
    w,h=x['width'],x['height']
    scale=min(150/w,167/h,.26)
    p=doc.add_paragraph()
    p.alignment=Align.CENTER
    p.paragraph_format.keep_with_next=True
    p.paragraph_format.space_before=Pt(8)
    p.add_run().add_picture(BytesIO((folder/x['id']).read_bytes()),width=Mm(w*scale))

def chart(doc,x,num):
    g=x['grid']
    h=g[0]
    rows=g[1:]
    b=Workbook()
    s=b.active
    s.title='数据'
    s.append(h)
    for r in rows:s.append([r[0]]+[float(v) if v else None for v in r[1:]])
    for row in s:
        for c in row:
            if isinstance(c.value,str):c.data_type='s'
    s.column_dimensions['A'].width=36
    charts=[]
    for j,label in enumerate(h[1:],2):
        separate=len(h)==3 and set(h[1:])=={'径流量','密度'}
        if not charts or separate:
            ch=BarChart() if len(h)==2 else LineChart()
            ch.y_axis.delete=ch.x_axis.delete=False
            ch.legend.position='b'
            ch.x_axis.tickLblSkip=max(1,len(rows)//12)
            if len(h)==2 and len(rows)>20:
                ch.type='bar'
                ch.x_axis.tickLblSkip=1
            if separate:
                ch.y_axis.title=label
                if charts:
                    ch.y_axis.axId=200
                    ch.y_axis.crosses='max'
                    ch.y_axis.majorGridlines=None
            charts.append(ch)
        ch.add_data(Reference(s,min_row=1,max_row=len(g),min_col=j),titles_from_data=True)
        ser=ch.series[-1]
        ser.cat=AxDataSource(strRef=StrRef(f="'数据'!$A$2:$A$"+str(len(g)),strCache=StrData(ptCount=len(rows),pt=[StrVal(idx=k,v=r[0]) for k,r in enumerate(rows)])))
        ser.val.numRef.numCache=NumData(ptCount=len(rows),formatCode='General',pt=[NumVal(idx=k,v=float(r[j-1])) for k,r in enumerate(rows) if r[j-1]])
        ser.tx.strRef.strCache=StrData(ptCount=1,pt=[StrVal(idx=0,v=label)])
        color=['185565','BF6335','488C6B','7D5786'][(j-2)%4]
        if len(h)==2:ser.graphicalProperties.solidFill=color
        else:
            ser.smooth=False
            ser.graphicalProperties.line.solidFill=color
            ser.graphicalProperties.line.width=23000
    if len(charts)==2:charts[0]+=charts[1]
    pkg=doc.part.package
    part=Part(PackURI(f'/word/charts/chart{num}.xml'),'application/vnd.openxmlformats-officedocument.drawingml.chart+xml',None,pkg)
    wb=Part(PackURI(f'/word/embeddings/data{num}.xlsx'),'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',save(b),pkg)
    rid=part.relate_to(wb,RT.PACKAGE)
    rel='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    extra=f'<externalData xmlns:r="{rel}" r:id="{rid}"><autoUpdate val="0"/></externalData>'
    part._blob=tostring(charts[0]._write()).decode().replace('</chartSpace>',extra+'</chartSpace>').encode()
    ref=doc.part.relate_to(part,RT.CHART)
    height=5700000 if len(h)==2 and len(rows)>20 else 2870000
    p=doc.add_paragraph()
    p.alignment=Align.CENTER
    p.paragraph_format.keep_with_next=True
    p.add_run()._r.append(parse_xml(f'''<w:drawing xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
        xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:c="{C}" xmlns:r="{rel}">
        <wp:inline><wp:extent cx="5450000" cy="{height}"/><wp:docPr id="{num}" name="图表{num}"/>
        <a:graphic><a:graphicData uri="{C}"><c:chart r:id="{ref}"/></a:graphicData></a:graphic></wp:inline></w:drawing>'''))
