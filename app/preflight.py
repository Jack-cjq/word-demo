"""Validate the local services without generating text or changing model residency."""
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from atlas.inference import WIDTH
from atlas.budget9 import CAPACITY
from atlas.retrieval import Engine
from settings import BASE, HOST, DEFAULT_MODEL, SMALL, check


def request(endpoint):
    with urlopen(endpoint, timeout=20) as res:
        return json.load(res)


def main():
    with TemporaryDirectory(dir=Path('/data')) as temp:
        db = sqlite3.connect(Path(temp) / 'probe.db')
        try:
            db.execute("CREATE VIRTUAL TABLE probe USING fts5(body,tokenize='trigram')")
        finally:
            db.close()
    print('数据目录可写，全文检索可用')
    props = request(BASE + '/props')
    check(props['model_alias'] == SMALL and props['total_slots'] == WIDTH and
          props['default_generation_settings']['n_ctx'] == CAPACITY, '小模型别名、并行路数或上下文不匹配')
    print('逐表分析服务配置正确')
    tags = request(HOST + '/api/tags')['models']
    check(any(m['name'] == DEFAULT_MODEL for m in tags), 'Ollama 中未找到 REPORT_MODEL 指定的完整模型名')
    print('Ollama 可达，已找到指定模型')
    check(Engine('embedding').run(['环境影响']).shape[0] == 1, '向量推理失败')
    check(Engine('rank').run([('环境影响', '环境影响评价')]).shape == (1,), '重排推理失败')
    print('本地 BGE 向量和重排推理正常')
    if any(m['size_vram'] for m in request(HOST + '/api/ps')['models']):
        print('注意，Ollama 仍占用显存，请待现有任务结束并释放显存后再新建编制任务。')


if __name__ == '__main__':
    main()
