"""Re-open a native export. Validate source rows, merged cells, images and embedded values."""
from io import BytesIO
from zipfile import ZipFile
import hashlib
from lxml import etree
from openpyxl import load_workbook
from settings import check

def inspect_export(folder,p,r,raw):
    idx={x['id']:x for x in p['items']}
    assets=[idx[k] for n in r['nodes'] for k in n['assets']]
    s=dict(tables=0,rows=0,charts=0,images=0,values=0,missing=0)
    with ZipFile(BytesIO(raw)) as z:
        check(z.testzip() is None,'Word 压缩包损坏')
        root=etree.fromstring(z.read('word/document.xml'))
        links=etree.fromstring(z.read('word/_rels/document.xml.rels'))
        targets={a.get('Id'):a.get('Target')for a in links}
        tables=root.findall('.//{*}tbl')
        images=root.findall('.//{*}blip')
        charts=root.findall('.//{*}chart')
        for x in assets:
            k=x['id']
            if x['kind']=='image':
                link=images[s['images']].get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed')
                actual=z.read('word/'+targets[link])
                check(hashlib.sha256(actual).digest()==hashlib.sha256((folder/k).read_bytes()).digest(),'图件不符 '+k)
                s['images']+=1
                continue
            grid=x['grid']
            if x['kind']=='chart':
                s['charts']+=1
                data=z.read(f"word/embeddings/data{s['charts']}.xlsx")
                book=load_workbook(BytesIO(data),data_only=True,read_only=True)
                for i,(source,row) in enumerate(zip(grid,book.active.values,strict=True)):
                    for j,(v,y) in enumerate(zip(source,row,strict=True)):
                        if not i or not j:
                            check(v==(y or ''),'图表标签有误 '+k)
                        elif v:
                            check(y==float(v),'图表数值有误 '+k)
                            s['values']+=1
                        else:
                            check(y is None,'图表缺测值被替换 '+k)
                            s['missing']+=1
                book.close()
                continue
            table=tables[s['tables']]
            s['tables']+=1
            for i,(source,row) in enumerate(zip(grid,table.findall('./{*}tr'),strict=True),1):
                values=[]
                for cell in row.findall('./{*}tc'):
                    t=''.join(a.text or '' for a in cell.findall('.//{*}t'))
                    span=cell.find('./{*}tcPr/{*}gridSpan')
                    width=1 if span is None else int(next(iter(span.attrib.values())))
                    values.extend([t]+['']*(width-1))
                check([v.replace('\n','') for v in source]==values,f'表 {k} 第 {i} 行与上传资料不一致')
                s['rows']+=1
        check((len(tables),len(images),len(charts))==(s['tables'],s['images'],s['charts']),'Word 图表数量不匹配')
    return s
