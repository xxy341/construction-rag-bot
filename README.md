# 施工规范问答机器人（RAG）

一个面向建筑施工安全场景的检索增强问答服务：把规范/交底/企业规程灌进知识库，用自然语言提问，返回**带出处、可拒答**的答案。定位是「能部署上线、带可观测与成本意识」的最小可交付产品，不是调 API 的 demo。

---

## 1. 架构

```mermaid
flowchart LR
  A[data/raw 规范文档] --> B[chunker 段落感知切片]
  B --> C[embedding 向量化]
  C --> D[ChromaDB 向量库]
  B --> E[chunks.json]
  E --> F[BM25 关键词索引]
  Q[用户提问] --> R[hybrid retriever: 向量 + BM25, RRF 融合]
  D --> R
  F --> R
  R --> G{top_vec_sim ≥ 阈值?}
  G -- 否 --> H[拒答 + 记录 miss_log]
  G -- 是 --> I[generator: DeepSeek 生成 + 引用约束]
  I --> J[答案 + 来源]
  R --> K[(calls.jsonl: 耗时/token/命中)]
```

技术选型：FastAPI · ChromaDB · DeepSeek（chat）· bge-m3 托管 embedding · rank_bm25 + jieba 混合检索。

---

## 2. 快速开始（在 Ubuntu / VM 终端执行）

```bash
# 1) 建虚拟环境并装依赖
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 2) 配密钥（不要提交进 Git）
cp .env.example .env   # 填入 DeepSeek 与 embedding 的真实 Key

# 3) 自检 embedding 连通
python embedding.py

# 4) 建库（先把脱敏规范放进 data/raw，已附一条示例）
python ingest.py

# 5) 起服务
uvicorn app:app --host 0.0.0.0 --port 8000
#   打开 http://<你的IP>:8000/docs，用 Swagger 直接测 /ask

# 6) 跑评测，拿到召回命中率数字
python eval/run_eval.py
```

预期：问「基坑支护的监测点间距宜控制在多少？」→ 返回含「20m」并标注来源的回答；问一个库里没有的问题（如「混凝土坍落度允许偏差」）→ 走拒答并记入 `logs/miss_log.jsonl`。

---

## 3. 目录结构

```
construction-rag-bot/
├── app.py            FastAPI 后端 /ask /health /stats
├── ingest.py         建库：切片→向量化→写 Chroma
├── retriever.py      混合检索（向量 + BM25 + RRF）+ 拒答门控
├── generator.py      生成（引用约束 + 幻觉兜底）
├── chunker.py        段落感知切片
├── embedding.py      embedding API 封装
├── logger_store.py   调用日志 / 漏答记录 / 统计
├── config.py         配置集中读取（.env）
├── data/raw/         语料（示例 sample_spec.md，替换为脱敏真实资料）
├── build/            运行产物（chroma/、chunks.json，已 gitignore）
├── logs/             calls.jsonl / miss_log.jsonl（已 gitignore）
└── eval/             eval_set.json + run_eval.py
```

---

## 4. 核心设计决策（面试就讲这几点）

- **为什么混合检索而非纯向量**：规范编号、限值（"JGJ59""20m"）是精确词，纯向量易漏召；BM25 补足关键词命中，RRF 融合两路排名。
- **为什么用向量相似度做拒答门控**：BM25 分数无统一量纲，cosine 相似度阈值语义清晰，便于解释「为什么没答案就拒」。
- **为什么不用 LangChain**：本服务要求检索/门控/引用/日志每一步可控可解释，框架的自动编排反而不利于排查，故选原生 SDK。
- **幻觉控制**：低温度 + 强制依据资料 + 资料不足直接拒，而非硬答。
- **成本意识**：从「全文塞入」改为「检索 Top-K 拼接」，token 成本显著下降（见下）。

---

## 5. 量化指标（跑完评测后填这几个数）

| 指标 | 纯向量 | 混合检索（本实现） |
|------|--------|--------------------|
| Top-5 召回命中率 | ___% | ___% |
| 单次平均 token | ___ | ___ |
| 平均响应延迟 | ___ms | ___ms |
| 拒答正确率 | ___% | ___% |

> 填法：把 `retriever.py` 里 BM25 那段临时注释掉跑一次得「纯向量」，恢复得「混合」；token 与延迟看 `/stats`。有数字才证明是干出来的，不是背的。

---

## 6. 已知限制 / 边界（诚实声明，加分项）

- 示例语料为按通用工程常识改写的合成文本，非逐字引用任何现行标准；上线前须替换为企业真实且已授权的规范库。
- 拒答阈值需按真实数据分布标定，当前 0.45 为占位值。
- 暂含重排序(Reranker)、多轮改写、权限与高并发，属后续迭代；当前为单机可演示原型。
- 全程未接入任何内部/客户机密数据。

---

## 7. 下一步（写进 README 的 TODO，体现路线感）

接入 Reranker 提升精排 → 多轮对话查询改写 → 用 pgvector 替换本地 Chroma 做生产化 → 加 Langfuse 式可观测面板。
