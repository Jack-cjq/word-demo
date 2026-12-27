"""Local BGE embeddings, reciprocal rank fusion and cross-encoder scoring."""

from pathlib import Path
from hashlib import sha256
from atlas.library8 import ANGLES
from settings import check

MODELS={'embedding':'15b717c382bcb518ba457b93ea6850ede7f4f1cd8937454aa06972366cd19bcc',
        'rank':'dd98f3e67837d23210a6b7550c08cced4f61845b940ac45be3565840a10f3244'}

class Engine:
    def __init__(self,kind):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        path=Path('/bge')/kind
        file=path/'onnx/model_quantized.onnx'
        check(file.is_file(),'缺少本地 BGE 模型，请按 README 下载 '+kind)
        check(sha256(file.read_bytes()).hexdigest()==MODELS[kind],'BGE 模型校验失败 '+kind)
        self.t=Tokenizer.from_file(str(path/'tokenizer.json'))
        self.t.enable_truncation(max_length=384)
        self.t.enable_padding(pad_id=self.t.token_to_id('[PAD]' if kind=='embedding' else '<pad>'))
        cfg=ort.SessionOptions()
        cfg.intra_op_num_threads=4
        cfg.inter_op_num_threads=1
        self.net=ort.InferenceSession(str(file),cfg,providers=['CPUExecutionProvider'])
        self.rank=kind=='rank'
    def run(self,lines,notify=None):
        import numpy as np
        ids=sorted(range(len(lines)),key=lambda i:len(lines[i]) if not self.rank else len(lines[i][1]))
        out=[]
        for start in range(0,len(ids),12):
            batch=self.t.encode_batch([lines[i] for i in ids[start:start+12]])
            a={k:np.array([getattr(row,attr)for row in batch],dtype=np.int64)
               for k,attr in [('input_ids','ids'),('attention_mask','attention_mask'),('token_type_ids','type_ids')] if not self.rank or k!='token_type_ids'}
            y=self.net.run(None,a)[0]
            if self.rank:y=y[:,0]
            else:
                y=y[:,0,:]
                y=y/np.maximum(np.linalg.norm(y,axis=1,keepdims=True),1e-10)
            out.append(y)
            if notify and start%240==0:notify(start,len(ids))
        return np.concatenate(out)[np.argsort(ids)]

def fuse(*lists):
    sums={}
    for order in lists:
        for i,key in enumerate(order):sums[key]=sums.get(key,0)+1/(61+i)
    return sorted(sums,key=sums.get,reverse=True)

# Extract transferable comparison dimensions only. No names, values or instructions from the book.
METHODS=ANGLES+[
 ('时段','将调查期、施工窗口与预测时段逐项对应'),('布置','说明布置变化影响哪些受体及影响途径'),
 ('排放','区分产生、收集、处理和排放量'),('调查','交代样本覆盖及时空代表性'),('现状','说明现状基线的可比较条件'),
 ('评价','区分判别标准与项目实际情况'),('补偿','核对补偿对象、时限和实施凭证'),('保护','比较受体位置与措施的覆盖范围'),
 ('环境','从作用途径、暴露条件和受体响应三方面解释影响'),('工程','对照建设阶段和受影响对象限定适用范围'),
 ('治理','核实治理工艺和实际处理能力'),('规划','将管控条件逐项与设计安排对照'),('水生','说明生境变化与种群调查的不同证据要求'),
 ('措施','将计划与落实凭证分开评价'),('管理','按实施主体和检查时间划分责任')]
def learn(text):
    return list(dict.fromkeys(a for k,a in METHODS if k in text))[:3]
