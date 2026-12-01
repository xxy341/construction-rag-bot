"""建库：读 data/raw 下文档 → 切片 → embedding → 存成 numpy 向量矩阵 + chunks.json。
（小规模语料用纯 numpy 暴力检索，零编译依赖；上生产再换 pgvector。）
用法：  python ingest.py
"""
import json
from pathlib import Path
import numpy as np
import config
import embedding
import chunker


def run():
    config.BUILD_DIR.mkdir(parents=True, exist_ok=True)
    files = [f for f in Path(config.RAW_DIR).glob("*")
             if f.is_file() and f.suffix.lower() in (".md", ".txt")]
    if not files:
        print("[!] data/raw 下没有 .md/.txt 文档，先放几份规范进去")
        return

    all_chunks = []
    for f in files:
        cs = chunker.chunk_file(f)
        all_chunks.extend(cs)
        print(f"  {f.name} -> {len(cs)} 块")
    print(f"合计 {len(all_chunks)} 块，开始向量化...")

    texts = [c["text"] for c in all_chunks]
    vectors = embedding.embed(texts)

    mat = np.array(vectors, dtype=np.float32)
    # 归一化：之后"点积"就等于"余弦相似度"，检索时省一步
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    mat = mat / norms

    np.save(config.VECTORS_NPY, mat)
    # chunks.json 与向量矩阵行号一一对应，检索靠它取回原文/来源
    with open(config.CHUNKS_JSON, "w", encoding="utf-8") as f:
        json.dump(all_chunks, f, ensure_ascii=False)

    print(f"[✓] 建库完成：{mat.shape[0]} 条向量 (维度 {mat.shape[1]}) -> build/vectors.npy")


if __name__ == "__main__":
    run()
