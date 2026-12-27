import csv,re,zipfile,math
from io import BytesIO,StringIO
from pathlib import Path
from decimal import Decimal
from docx import Document
from docx.image.image import Image
from openpyxl import load_workbook
from settings import check
from studio.topics import classify,CHAPTERS

NAMES={'水道':'河段','整治长度':'整治里程','点位':'断面','监测断面':'断面','年份':'年度','年份段':'年度'}
RANGE={'河段','河段长度','整治里程','整治岸线'}
WATER={'断面','年度','指标','均值'}

def archive(data):
    with zipfile.ZipFile(BytesIO(data)) as z:
        files=[i for i in z.infolist() if not i.is_dir() and not i.filename.startswith('__MACOSX/')]
        check(len(files)<=500 and sum(i.file_size for i in files)<=150000000,'解压后限 150 MB、500 份文件')
        for i in files:
            check(not i.flag_bits&1,'请先解密资料包')
            yield Path(i.filename).name,z.read(i)

def sheets(name,raw):
    if name.lower().endswith('.csv'):
        yield Path(name).stem,list(csv.reader(StringIO(raw.decode('utf-8-sig')))),[]
        return
    with zipfile.ZipFile(BytesIO(raw)) as z:
        check(sum(i.file_size for i in z.infolist())<80000000,'工作簿过大')
    wb=load_workbook(BytesIO(raw),keep_links=False)
    for s in wb:
        check(s.max_column<=100 and s.max_row*s.max_column<=250000,'单页不超过 100 列和 25 万格')
        grid=[]
        for row in s.rows:
            check(not any(c.data_type in ['e','f'] for c in row),s.title+' 存在公式或错误，请先粘贴成值')
            grid.append(['' if c.value is None else str(c.value) for c in row])
        yield s.title,grid,sorted([list(m.bounds) for m in s.merged_cells.ranges])
    wb.close()

def parse_grid(sheet,g,merges):
    check(g and len(g[0]) and len(g)>=2,sheet+' 至少需要表头和一行数据')
    if g[0][0]=='图名' and len(g[0])>1:
        check(len(g)>=3 and all(g[1]) and all(r[0] for r in g[2:]),sheet+' 请补全序列名和类别')
        check(all(math.isfinite(float(v)) for row in g[2:] for v in row[1:] if v),sheet+' 图表数据须为数字')
        return [('chart',g[0][1],g[1:],[])]
    if sum(bool(v) for v in g[0])==1 and g[0][0] and len(g[0])>1:
        title=g.pop(0)[0]
        merges=[[a,b-1,c,d-1] for a,b,c,d in merges if b>1]
    else:title=sheet
    labels=[re.split('[（(]',v.strip())[0] for v in g[0]]
    labels=[NAMES.get(v,v) for v in labels]
    if set(labels)==WATER and len(labels)==4:
        unit=g[0][labels.index('均值')][2:]
        check(unit,'均值列请注明单位')
        groups={}
        for row in g[1:]:
            r=dict(zip(labels,row))
            check(all(row) and Decimal(r['均值'])>=0,'请补齐非负监测值')
            key=(r['断面'],r['年度'])
            values=groups.setdefault(r['指标'],{})
            check(key not in values,'同一断面、年度和指标存在重复记录')
            values[key]=r['均值']
        result=[]
        for indicator,values in groups.items():
            years=sorted({k[1] for k in values})
            sites=list(dict.fromkeys(k[0] for k in values))
            result.append(('table',indicator+'年度水质均值'+unit,[['断面']+years]+[[s]+[values.get((s,y),'') for y in years] for s in sites],[]))
        return result
    if set(labels)==RANGE and len(labels)==4:title='工程整治范围与规模'
    return [('table',title,g,merges)]

def collect(folder,files,*,append=False):
    notes=[];items=[];sources=[]
    def add(kind,title,source,grid=None,merges=None):
        chapter,topic=classify(title,' '.join(grid[0]) if grid else '')
        item=dict(id=str(len(items)+1),kind=kind,title=title,source=source,chapter=chapter,topic=topic)
        if grid:
            check(len(grid)>=2 and len(grid[0])<=100 and all(len(r)==len(grid[0]) for r in grid),source+' 请检查行列是否对齐')
            item.update(grid=grid,merges=merges)
        items.append(item)
        return item
    for name,raw in files:
        suffix=Path(name).suffix.lower()
        check(name not in sources,'资料重名，请更名后再上传 '+name)
        sources.append(name)
        if suffix in ['.txt','.docx']:
            if suffix=='.docx':
                doc=Document(BytesIO(raw))
                check(not doc.tables and not doc.inline_shapes,'说明文档仅接收文字，请另上传数据和图片')
                note='\n'.join(p.text for p in doc.paragraphs)
            else:note=raw.decode('utf-8-sig')
            notes.extend(s.strip() for s in note.splitlines() if s.strip())
        elif suffix in ['.csv','.xlsx']:
            for sheet,g,m in sheets(name,raw):
                for kind,title,grid,merges in parse_grid(sheet,g,m):
                    add(kind,title,name+' / '+sheet,grid,merges)
        elif suffix in ['.jpg','.jpeg','.png']:
            img=Image.from_blob(raw)
            check(img.content_type in ['image/jpeg','image/png'],'请使用 PNG 或 JPEG 图片')
            it=add('image',re.sub(r' \d{3}$','',Path(name).stem),name)
            it.update(mime=img.content_type,width=img.px_width,height=img.px_height)
            (folder/it['id']).write_bytes(raw)
        else:raise ValueError('未支持的文件 '+name)
    if append:
        check(items and not notes,'仅可追加数据表和图件')
        return items,sources
    check(notes and len(notes[0])<=100 and sum(map(len,notes))<=3000,'请附 3000 字以内的简短说明，首行写项目名')
    check(any(x['kind']=='table' for x in items),'请至少提供一张明细数据表')
    check(len(items)<=600,'项目最多接收 600 项资料')
    return dict(name=notes[0].removeprefix('项目名称：'),brief='\n'.join(notes[1:]),items=items,sources=sources,chapters=CHAPTERS)
