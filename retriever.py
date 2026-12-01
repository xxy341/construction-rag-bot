"""混合检索：numpy 余弦召回(语义) + BM25 召回(精确词，如规范编号/限值)，RRF 融合。
门控用向量 cosine 相似度决定要不要拒答。小规模语料，暴力点积足够。"""
import json
from pathlib import Path
import numpy as np
import jieba
from rank_bm25 import BM25Okapi
import config
import embedding

_vecs = np.load(config.VECTORS_NPY)                 # (N, D) 已归一化
_chunks = json.loads(Path(config.CHUNKS_JSON).read_text(encoding="utf-8"))
_id2idx = {c["id"]: i for i, c in enumerate(_chunks)}
_bm25 = BM25Okapi([list(jieba.cut(c["text"])) for c in _chunks])


def retrieve(question, top_k=None):
    top_k = top_k or config.VECTOR_TOP_K

    # 1) 向量召回：问题向量与所有文档向量做余弦(已归一化→点积)
    qv = np.array(embedding.embed_one(question), dtype=np.float32)
    qn = np.linalg.norm(qv) or 1.0
    qv = qv / qn
    sims = _vecs @ qv
    cand = np.argsort(-sims)[:config.RETRIEVE_CANDIDATES]
    vec_ids = [_chunks[i]["id"] for i in cand]
    top_vec_sim = float(sims[cand[0]]) if len(cand) else 0.0

    # 2) BM25 召回（关键词命中，对"20m""JGJ59"这类精确词更稳）；USE_BM25=0 时跳过，用于 A/B 对照
    if config.USE_BM25:
        bm25_scores = _bm25.get_scores(list(jieba.cut(question)))
        bm_order = np.argsort(-bm25_scores)[:config.RETRIEVE_CANDIDATES]
        bm_ids = [_chunks[i]["id"] for i in bm_order]
    else:
        bm_ids = []

    # 3) RRF 融合两路排名
    def rrf(order):
        s = {}
        for rank, cid in enumerate(order):
            s[cid] = s.get(cid, 0) + 1 / (60 + rank + 1)
        return s
    fused = rrf(vec_ids)
    for cid, v in rrf(bm_ids).items():
        fused[cid] = fused.get(cid, 0) + v

    ranked = sorted(fused.items(), key=lambda x: -x[1])[:top_k]

    hits = []
    for cid, score in ranked:
        c = _chunks[_id2idx[cid]]
        hits.append({"id": cid, "text": c["text"], "source": c["source"],
                     "score": round(score, 5)})

    # 判定：向量最高相似度低于阈值 → 认为库里没有相关内容
    refused = top_vec_sim < config.SIM_THRESHOLD
    return hits, {"top_vec_sim": round(top_vec_sim, 4), "refused": refused}
