"""Project-scoped batching. A single coordinator publishes progress and commits results."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from contextlib import contextmanager
from urllib.request import urlopen
from urllib.error import HTTPError,URLError
from threading import Lock
import fcntl,json,time
from studio.store import SMALL,DEFAULT_MODEL
from settings import BASE,check,HOST

WIDTH=4
_large=Lock()
_write=Lock()

def log(f,**data):
    with _write,(f/'timing.jsonl').open('a',encoding='utf8') as h:
        h.write(json.dumps(dict(time=time.time(),**data),ensure_ascii=False)+'\n')

@contextmanager
def session(f,p):
    lockdir=f.parent.parent/'atlas' if f.parent.name=='ten' and (f.parent.parent/'atlas').is_dir() else f.parent
    with (lockdir/'gpu.lock').open('a') as fd:
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError as exc:raise ValueError('另有编制任务正在使用本地显卡，请在其完成后重试')from exc
        yield

def props(url):
    with urlopen(url+'/props',timeout=330) as reply:return json.load(reply)

def switch(f,model):
    """Avoid simultaneous residency on the 24 GB laptop GPU."""
    started=time.monotonic()
    while True:
        check(time.monotonic()-started<330,'推理服务未就绪，检查已加载模型和容器状态')
        try:info=props(BASE)
        except HTTPError as exc:
            if exc.code!=503:raise
            time.sleep(2)
            continue
        except URLError as exc:
            if not isinstance(exc.reason,ConnectionRefusedError):raise
            time.sleep(1)
            continue
        if model!=SMALL and not info['is_sleeping']:
            time.sleep(1)
            continue
        break
    check(info['model_alias']==SMALL and info['total_slots']==WIDTH and
          info['default_generation_settings']['n_ctx']==16384,'小模型并行服务与显存预算不符')
    with urlopen(HOST+'/api/ps',timeout=15) as response:
        live=json.load(response)['models']
    check(not any(m['size_vram'] and (model==SMALL or m['name']!=model or m['context_length']>16384)
                  for m in live),'本机还有模型占用显存，请释放显存后续跑')
    log(f,stage='切换模型',model=model,seconds=round(time.monotonic()-started,2))

def structured(f,payload,stage):
    """Concurrent CPU preparation, one native GPU context, unchanged sampling."""
    from atlas.budget9 import post
    if (f/'run.json').is_file():
        from studio.store import read
        run=read(f,'run')
        if run['version'] in (14,15):
            payload=dict(payload,options=dict(payload['options'],num_gpu=run['gpuLayers']))
    check(payload['model']==DEFAULT_MODEL and payload['options']['num_ctx']==16384,'复核模型预算不符')
    begin=time.monotonic()
    with _large:
        start=time.monotonic()
        raw=post(HOST,'api/generate',dict(payload,keep_alive='30s'))
        if 'num_gpu' in payload['options']:
            with urlopen(HOST+'/api/ps',timeout=15) as response:
                live=json.load(response)['models']
            check(sum(m['size_vram'] for m in live)<=(16419662068 if run['version']==15 else 17476983192),'显存分配超出基准，已停止后续任务')
    a=raw['prompt_eval_count'];b=raw['eval_count']
    log(f,stage=stage,model=DEFAULT_MODEL,seconds=round(time.monotonic()-start,2),tokens=a,
        load_ns=raw.get("load_duration"),prefill_ns=raw.get("prompt_eval_duration"),decode_ns=raw.get("eval_duration"),
        out=b,stop=raw['done_reason'],queue=round(start-begin,3),active=1,total=a+b)
    check(raw['model']==DEFAULT_MODEL and raw['done_reason']=='stop' and raw['response'].strip()
          and a+b<16384 and '<think>'not in raw['response'],'27B 复核结果不完整 '+str((a,b,raw['done_reason'])))
    return raw

def complete(f,prompt,model,limit,seed,temp):
    if model==DEFAULT_MODEL:
        raw=structured(f,dict(model=model,prompt=prompt,stream=False,think=False,
          options=dict(num_ctx=16384,num_predict=limit,seed=seed,temperature=temp)),'撰写')
        return dict(body=raw['response'].strip(),model=model,tokens=raw['prompt_eval_count'],out=raw['eval_count'])
    check(model==SMALL,'未知推理模型')
    messages=[dict(role='system',content='你是中文环境影响评价技术报告编写人员，严格依据资料行文。'),
              dict(role='user',content=prompt)]
    params=dict(model=model,messages=messages,temperature=temp,seed=seed,max_tokens=limit,
                stream=False,cache_prompt=False,repeat_penalty=1.08)
    from atlas.budget9 import generate
    start=time.monotonic()
    result,stats=generate(BASE,params)
    choice=result['choices'][0]
    text=choice['message']['content'].strip()
    u=result['usage'];a=u['prompt_tokens'];b=u['completion_tokens']
    log(f,stage='取证',model=model,seconds=round(time.monotonic()-start,2),tokens=a,out=b,stop=choice['finish_reason'],**stats)
    if result['model']!=model:raise RuntimeError('推理服务返回了错误的模型')
    check(choice['finish_reason']=='stop' and text and a+b<16384 and '<think>'not in text,
          '模型未完整输出 '+str((choice['finish_reason'],a,b)))
    return dict(body=text,model=model,tokens=a,out=b)

def dispatch(f,stage,jobs,work,commit):
    if not jobs:return
    start=time.monotonic()
    with ThreadPoolExecutor(max_workers=WIDTH if stage=='逐表分析' else 2)as pool:
        pending={pool.submit(work,job):job for job in jobs}
        try:
            for future in as_completed(pending):
                commit(pending[future],future.result())
        finally:
            for future in pending:future.cancel()
    log(f,stage=stage,jobs=len(jobs),elapsed=round(time.monotonic()-start,2))
