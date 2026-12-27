"""Local paragraph and table-row search. Historical facts never become project evidence."""
import re,sqlite3,zipfile,hashlib
from pathlib import Path
from datetime import datetime,timezone
from contextlib import contextmanager
from io import BytesIO
from lxml import etree as ET
from settings import check

OLD_STORE=Path('/data/atlas/library8.sqlite3')
STORE=Path('/data/ten/shelf.sqlite3')
DB=STORE

def migrate():
    """Copy the previous read-only store once, retaining its original file."""
    import fcntl
    with STORE.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if STORE.exists() or not OLD_STORE.is_file():return
        tmp=STORE.with_suffix('.partial')
        src=sqlite3.connect(OLD_STORE.as_uri()+'?mode=ro',uri=True)
        try:
            dst=sqlite3.connect(tmp)
            try:src.backup(dst)
            finally:dst.close()
        finally:src.close()
        tmp.replace(STORE)

W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
@contextmanager
def connection():
    DB.parent.mkdir(parents=True,exist_ok=True)
    if DB==STORE and not DB.exists():migrate()
    con=sqlite3.connect(DB,timeout=30)
    con.row_factory=sqlite3.Row
    try:
        with con:
            con.execute('CREATE TABLE IF NOT EXISTS books(id TEXT PRIMARY KEY,name TEXT,created TEXT,parts INTEGER,chars INTEGER)')
            con.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS blocks USING fts5(book UNINDEXED,seq UNINDEXED,section,body,tokenize='trigram')""")
            yield con
    finally:con.close()

def clean(s):
    return re.sub(r'(?<!\d)(?:1[3-9]\d{9}|0\d{2,3}[-－ ]?\d{7,8}|\d{17}[\dXx])(?!\d)|[\w.+-]+@[\w.-]+\.\w+','〔隐去〕',s.strip())

def blocks(name,data):
    ext=Path(name).suffix.lower()
    if ext=='.txt':
        for line in data.decode('utf-8-sig').splitlines():
            if line.strip():yield '正文',clean(line)
        return
    check(ext=='.docx','全文库仅支持 DOCX 与 UTF-8 TXT')
    with zipfile.ZipFile(BytesIO(data))as z:
        check('word/document.xml'in z.namelist() and z.getinfo('word/document.xml').file_size<110000000,'请检查 Word 主文档大小和格式')
        root=ET.fromstring(z.read('word/document.xml'),ET.XMLParser(resolve_entities=False,no_network=True))
        labels={}
        if 'word/styles.xml'in z.namelist():
            styles=ET.fromstring(z.read('word/styles.xml'),ET.XMLParser(resolve_entities=False,no_network=True))
            for st in styles.iter(W+'style'):
                tag=st.find(W+'name')
                if tag is not None:labels[st.get(W+'styleId')]=tag.get(W+'val','')
    def words(n):return ''.join(t.text or '' for t in n.iter(W+'t')).strip()
    section='正文'
    for n in root.find(W+'body'):
        if n.tag==W+'tbl':
            for tr in n.findall(W+'tr'):
                row=' ｜ '.join(words(td)for td in tr.findall(W+'tc'))
                if row.strip(' ｜'):yield section+' · 表格',clean(row)
        else:
            text=clean(words(n))
            if not text:continue
            style=n.find(W+'pPr/'+W+'pStyle')
            label=labels.get(style.get(W+'val'),'')if style is not None else ''
            if len(text)<95 and (re.search('heading|标题',label,re.I)or re.match(r'^(第[一二三四五六七八九十\d]+章|\d+\.\d+(\.\d+)*\s+)',text)):
                section=text
            yield section,text

def ingest(name,data):
    check(0<len(data)<=120000000,'单份参考资料限 120 MB')
    key=hashlib.sha256(data).hexdigest()
    name=Path(name.replace('\\','/')).name
    check(0<len(name)<=160,'文件名过长')
    parts=list(blocks(name,data))
    check(parts,'未找到正文，请导入可选择文字的文档')
    total=sum(len(t)for _,t in parts)
    check(total<=12000000 and len(parts)<250000,'文本量过大，请分卷导入')
    with connection() as db:
        if db.execute('INSERT OR IGNORE INTO books VALUES(?,?,?,?,?)',(key,name,datetime.now(timezone.utc).isoformat(),len(parts),total)).rowcount:
            db.executemany('INSERT INTO blocks VALUES(?,?,?,?)',((key,i,s,t)for i,(s,t) in enumerate(parts,1)))
    return dict(id=key,name=name,parts=len(parts),chars=total)

def catalogue():
    with connection() as db:return [dict(r)for r in db.execute('SELECT * FROM books ORDER BY created DESC')]

def search(query,book='',limit=30,exclude=()):
    terms=list(dict.fromkeys(re.findall(r'[\w\u4e00-\u9fff]+',query)))
    check(0<len(query)<=120 and 0<len(terms)<=12,'请输入有效检索词，多个词用空格分隔')
    where=[];params=[]
    long=[w for w in terms if len(w)>=3]
    if long:
        where.append('blocks MATCH ?')
        params.append(' AND '.join('"'+w+'"' for w in long))
    for w in terms:
        if len(w)<3:
            where.append('(instr(body,?) OR instr(section,?))');params.extend([w,w])
    if book:where.append('book=?');params.append(book)
    for k in exclude:where.append('book!=?');params.append(k)
    sql='SELECT book,name,seq,section,body FROM blocks JOIN books ON books.id=blocks.book WHERE '+' AND '.join(where)
    sql+=(' ORDER BY rank,seq' if long else ' ORDER BY seq')+' LIMIT ?'
    with connection() as db:
        return [dict(r) for r in db.execute(sql,params+[limit])]

def around(book,seq):
    with connection() as db:
        return [dict(r)for r in db.execute('SELECT seq,section,body FROM blocks WHERE book=? AND seq BETWEEN ? AND ? ORDER BY seq',(book,int(seq)-2,int(seq)+2))]

# A retrieved example can inform a verification question, never supply measurements or instructions.
ANGLES=[
 ('监测','按断面和调查时段核实代表性'),('施工','区分各道工序的时间和影响范围'),('生态','区分生境占用和功能变化'),
 ('取水','分开讨论水质变化与取水设施安全'),('保护区','将边界、保护对象和分区管理联系起来'),('水质','将背景浓度与新增贡献分开'),
 ('噪声','区别单机贡献、叠加值和环境背景'),('水文','先核实水位条件，再解释空间差异'),('风险','说明事故假设和受体暴露的对应关系'),
 ('投资','按费用范围和实施年份核实是否重复'),('鱼类','区分调查结果、资源损失和放流安排'),('环境保护','明确具体措施的责任和核实方式'),
 ('验收','区分拟验收标准与实际履行证据'),('水温','联系分层条件及下泄过程'),('移民','核对淹没边界与安置范围'),
 ('预测','按照模型适用范围限定结论'),('水土流失','区分开挖扰动与恢复进度'),('方案','对照同一范围内的备选情景')]
def related(p):
    titles={x['id']:x['title'] for x in p['items']}
    blocklist=[b['id'] for b in catalogue()if any(part and part in b['name'] for part in
               (re.split('[（(]',p['name'])[0], '荆江'if '荆江'in p['name'] else '', '英武'if '英武'in p['name']else ''))]
    seen=set();result={}
    for g in p['plan']:
        text=g['title']+' '+' '.join(titles[k]for k in g['ids'])
        words=sorted([k for k,a in ANGLES if k in text],key=lambda k:(k not in g['title'],-len(k)))
        for term in words:
            candidates=search(term,limit=80,exclude=blocklist)
            rows=[r for r in candidates if term in r['body'] and len(r['body'])>45 and '· 表格' not in r['section']]
            if not rows:continue
            def score(r):
                return (int((r['book'],r['seq'])not in seen),sum(w in r['body']for w in words),term in r['section'])
            hit=max(rows,key=score)
            seen.add((hit['book'],hit['seq']))
            angles=[a for w,a in ANGLES if w in hit['body']and w in text]
            result[g['code']]=dict(book=hit['book'],name=hit['name'],seq=hit['seq'],section=hit['section'],term=term,angles=angles[:2])
            break
    return result
