"""混合检索：numpy 余弦召回(语义) + BM25 召回(精确词，如规范编号/限值)，RRF 融合。
门控用向量 cosine 相似度决定要不要拒答。小规模语料，暴力点积足够。

索引（向量矩阵 / 切块 / BM25）采用懒加载：单元测试导入本模块时不需要先跑 ingest.py。
"""
import json
from pathlib import Path
import numpy as np
import jieba
from rank_bm25 import BM25Okapi
import config
import embedding

_index_cache = {}


def _index():
    """懒加载并缓存检索索引。"""
    if not _index_cache:
        chunks = json.loads(Path(config.CHUNKS_JSON).read_text(encoding="utf-8"))
        _index_cache["vecs"] = np.load(config.VECTORS_NPY)      # (N, D) 已归一化
        _index_cache["chunks"] = chunks
        _index_cache["id2idx"] = {c["id"]: i for i, c in enumerate(chunks)}
        _index_cache["bm25"] = BM25Okapi([list(jieba.cut(c["text"])) for c in chunks])
    return _index_cache


def rrf_fuse(orders, k=60):
    """Reciprocal Rank Fusion：把多路召回的排名融合成一个分数。

    对每个 doc，score = Σ 1/(k + rank)，rank 从 0 开始。k 取 60 是信息检索里的常用值，
    作用是压制头部排名的绝对统治力，让"两路都靠前"的结果优于"单路极靠前"。
    """
    scores = {}
    for order in orders:
        for rank, cid in enumerate(order):
            scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank + 1)
    return scores


def should_refuse(top_vec_sim, bm25_top=0.0, threshold=None, bm25_min=None):
    """拒答门控：向量相似度低 **且** 关键词路也没有强命中，才判定为"库里没有"。

    为什么要第二道信号：实测发现（见 README 量化指标），仅看余弦相似度时，
    "60W 灯泡""安全带高挂低用"这类**关键词能对上、但语义相似度偏低**的题会被误拒，
    误拒率 4/53 = 7.5%。引入 BM25 最高分作为第二道信号后，误拒率降为 0，
    同时越界题（向量与关键词都低）仍然被正确拒答。

    局限：同域但库中确实没有的条款（如"混凝土外加剂掺量"），
    向量相似度可能仍然偏高（0.4~0.5），这类"主题相近但参数缺失"的情况
    仍需叠加关键实体校验才能解决，不是调阈值能救的。
    """
    threshold = config.SIM_THRESHOLD if threshold is None else threshold
    bm25_min = config.BM25_MIN_HIT if bm25_min is None else bm25_min
    return top_vec_sim < threshold and bm25_top < bm25_min


def retrieve(question, top_k=None):
    top_k = top_k or config.VECTOR_TOP_K
    idx = _index()
    vecs, chunks, id2idx = idx["vecs"], idx["chunks"], idx["id2idx"]

    # 1) 向量召回：问题向量与所有文档向量做余弦(已归一化→点积)
    qv = np.array(embedding.embed_one(question), dtype=np.float32)
    qn = np.linalg.norm(qv) or 1.0
    qv = qv / qn
    sims = vecs @ qv
    cand = np.argsort(-sims)[:config.RETRIEVE_CANDIDATES]
    vec_ids = [chunks[i]["id"] for i in cand]
    top_vec_sim = float(sims[cand[0]]) if len(cand) else 0.0

    # 2) BM25 召回（关键词命中，对"20m""JGJ59"这类精确词更稳）；USE_BM25=0 时跳过，用于 A/B 对照
    bm25_top = 0.0
    if config.USE_BM25:
        bm25_scores = idx["bm25"].get_scores(list(jieba.cut(question)))
        bm25_top = float(bm25_scores.max()) if len(bm25_scores) else 0.0
        bm_order = np.argsort(-bm25_scores)[:config.RETRIEVE_CANDIDATES]
        bm_ids = [chunks[i]["id"] for i in bm_order]
    else:
        bm_ids = []

    # 3) RRF 融合两路排名
    fused = rrf_fuse([vec_ids, bm_ids])
    ranked = sorted(fused.items(), key=lambda x: -x[1])[:top_k]

    hits = []
    for cid, score in ranked:
        c = chunks[id2idx[cid]]
        hits.append({"id": cid, "text": c["text"], "source": c["source"],
                     "score": round(score, 5)})

    refused = should_refuse(top_vec_sim, bm25_top)
    return hits, {"top_vec_sim": round(top_vec_sim, 4), "refused": refused,
                  "bm25_top": round(bm25_top, 3)}
