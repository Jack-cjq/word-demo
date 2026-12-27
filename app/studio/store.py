"""Local project storage and source row batching."""
import json,threading
from settings import DEFAULT_MODEL,check,SMALL
from studio.rows import expanded_rows

LOCK=threading.RLock()

def save(folder,name,data):
    file=folder/(name+'.tmp')
    file.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
    file.replace(folder/(name+'.json'))

def read(folder,name):
    return json.loads((folder/(name+'.json')).read_text(encoding='utf8'))

def batches(item):
    lines=['｜'.join(r) for r in expanded_rows(item)]
    start=1
    block=''
    for i,line in enumerate(lines,1):
        if len(block)+len(line)>4900:
            check(i>2 and i>start,'单行过长，请分开长文本')
            yield start,i-1,block
            block='续表，表头参照\n'+'\n'.join(lines[:2])+'\n'
            start=i
        block+=line+'\n'
        check(len(block)<7400,'单行过长，请分开长文本')
    yield start,len(lines),block
