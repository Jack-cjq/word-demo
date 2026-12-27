"""Bound total active contexts, including chat templates and worst-case outputs."""
from threading import Condition,Lock
from contextlib import contextmanager
from urllib.request import Request,urlopen
import json,time

CAPACITY=16384
MARGIN=96

class Budget:
    def __init__(self,limit=CAPACITY):
        self.limit=limit
        self.lock=Condition()
        self.free=limit
        self.peak=0
        self.active=0

    @contextmanager
    def reserve(self,n,width=4):
        if n<=0 or n>self.limit:raise ValueError(f'单任务上下文需 {n}，超出预算 {self.limit}，未送入推理')
        with self.lock:
            self.lock.wait_for(lambda:self.free>=n and self.active<width)
            self.free-=n
            self.active+=1
            peak=self.limit-self.free
            self.peak=max(self.peak,peak)
            count=self.active
        try:yield peak,count
        finally:
            with self.lock:
                self.active-=1
                self.free+=n
                self.lock.notify_all()

def post(url,path,data,timeout=420):
    req=Request(url+'/'+path,json.dumps(data,ensure_ascii=False).encode(),{'Content-Type':'application/json'})
    with urlopen(req,timeout=timeout) as reply:return json.load(reply)

budget=Budget()
templates=Lock()

def generate(url,params):
    # Tokenize on the same local server, never infer token counts from character counts.
    with templates:
        prompt=post(url,'apply-template',dict(messages=params['messages']))['prompt']
        tokens=len(post(url,'tokenize',dict(content=prompt,add_special=True,parse_special=True))['tokens'])
    limit=CAPACITY-tokens-MARGIN
    if limit<=0:raise ValueError('完整输入超出共享上下文，不能截取原始材料')
    if params['max_tokens']>limit:params=dict(params,max_tokens=limit)
    reserve=tokens+params['max_tokens']+MARGIN
    start=time.monotonic()
    with budget.reserve(reserve) as (total,count):
        waited=time.monotonic()-start
        raw=post(url,'v1/chat/completions',params)
        if raw['usage']['prompt_tokens']!=tokens:
            raise RuntimeError(f'模板分词不一致，预计 {tokens}，收到 {raw["usage"]["prompt_tokens"]}')
        return raw,dict(reserved=reserve,total=total,active=count,queue=round(waited,3))
