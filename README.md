# 施工规范问答机器人（RAG）

一个面向建筑施工安全场景的检索增强问答服务：把规范/交底/企业规程灌进知识库，用自然语言提问，返回**带出处、可拒答**的答案。定位是「能部署上线、带可观测与成本意识」的最小可交付产品，不是调 API 的 demo。

**技术栈**：Python · FastAPI · numpy（自实现余弦检索）· DeepSeek（chat）· 智谱 embedding-3（2048 维）· rank_bm25 + jieba（BM25 关键词召回）· RRF 融合。

---

## 1. 架构

```mermaid
flowchart LR
  A[data/raw 规范文档] --> B[chunker 段落感知切片]
  B --> C[embedding 向量化 · 智谱 embedding-3]
  C --> D[(build/vectors.npy 归一化向量矩阵)]
  B --> E[(build/chunks.json)]
  E --> F[BM25 关键词索引]
  Q[用户提问] --> R[hybrid retriever 向量+BM25 RRF 融合]
  D --> R
  F --> R
  R --> G{top_vec_sim ≥ 阈值?}
  G -- 否 --> H[拒答 + 写 miss_log]
  G -- 是 --> I[generator DeepSeek 生成 + 引用约束]
  I --> J[答案 + 来源]
  R --> K[(calls.jsonl 耗时/token/命中)]
```

数据流一句话：**文档切片 → 智谱 embedding-3 向量化 → 归一化存入 numpy 矩阵；提问时同一模型向量化问题 → 与文档向量算余弦 + BM25 关键词双路召回 → RRF 融合 → 相似度门控决定"答"还是"拒" → 命中才调用 DeepSeek 生成带引用的答案。**

---

## 2. 快速开始

### Windows（cmd）

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      :: 填入 DeepSeek / 智谱 的真实 Key（不要提交进 Git）
python embedding.py         :: 自检 embedding 连通，期望输出 dim = 2048
python ingest.py            :: 建库：切片 → 向量化 → 写 build/vectors.npy
uvicorn app:app --port 8000 :: 起服务，开 http://127.0.0.1:8000/docs 用 Swagger 测 /ask
python demo.py              :: 端到端冒烟：3 个问题（含 1 个应拒答）
python eval/run_eval.py     :: 跑评测集，拿召回命中率
```

### Linux / macOS（bash）

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python embedding.py && python ingest.py
uvicorn app:app --port 8000
python eval/run_eval.py
```

> `.env` 已在 `.gitignore` 中，Key 不会进入仓库。
> 语料：把脱敏后的规范/交底放进 `data/raw/`（已附一条示例 `sample_spec.md`），再跑 `ingest.py` 重建库。

---

## 3. 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/ask` | `{"question": "..."}` → 答案 + 来源 + 是否拒答 + 相似度 + 耗时 + token |
| GET | `/health` | 健康检查 |
| GET | `/stats` | 最近 20 次调用统计（命中/拒答、耗时、token） |

---

## 4. 目录结构

```
construction-rag-bot/
├── app.py            FastAPI 后端：/ask /health /stats
├── ingest.py         建库：切片 → embedding → 归一化写 build/vectors.npy + chunks.json
├── retriever.py      混合检索（numpy 余弦 + BM25 + RRF 融合）+ 拒答门控
├── generator.py      生成（引用约束 + 资料不足即拒）
├── chunker.py        段落感知切片（超长段落带 overlap 切分）
├── embedding.py      embedding API 封装（OpenAI 兼容协议）
├── logger_store.py   调用日志 / 漏答记录 / 统计
├── config.py         配置集中读取（.env），业务参数不写死
├── data/raw/         语料目录（示例 sample_spec.md，替换为脱敏真实资料）
├── build/            运行产物：vectors.npy、chunks.json（已 gitignore）
├── logs/             calls.jsonl、miss_log.jsonl（已 gitignore）
└── eval/             eval_set.json + run_eval.py
```

---

## 5. 核心设计决策（面试就讲这几点）

- **为什么混合检索而不是纯向量**：规范编号与限值（"JGJ59"、"20m"）是精确词，纯向量容易漏召；BM25 补足关键词命中，RRF 融合两路排名。
- **为什么用向量相似度做拒答门控**：BM25 分数无统一量纲，cosine 相似度阈值语义清晰，便于解释"为什么没答案就拒"。
- **为什么不用 LangChain**：本服务要求检索/门控/引用/日志每一步可控可解释，框架的自动编排反而不利于排查与成本核算，故直接用原生 SDK。
- **为什么自己用 numpy 做向量检索**：开发环境是 Windows + Python 3.13，ChromaDB 依赖的 `chroma-hnswlib` 没有对应预编译包，pip 会退化成现场编译 C++ 扩展并失败。改为自实现归一化向量 + 点积余弦（几十行、零编译依赖），小规模语料下召回效果与向量库一致；生产化时再换 pgvector / Milvus。
- **幻觉控制**：低温度（0.2）+ 强制"只依据资料作答 + 标注引用编号" + 资料不足直接拒答，而不是硬凑一个答案。
- **成本意识**：从"把全文塞进 prompt"改为"检索 Top-K 拼接"，token 消耗显著下降（见第 6 节）。

---

## 6. 量化指标

评测集：`eval/eval_set.json`（6 题，其中 1 题为库外问题，用于验证拒答）。运行 `python eval/run_eval.py` 生成。

| 指标 | 数值 | 说明 |
|------|------|------|
| Top-5 召回命中率 | **6/6 = 100%** | ⚠️ 当前示例语料仅 2 块、评测题与语料同源，属"上限自测"，**不代表真实语料下的泛化能力**；换入真实规范库后需重测 |
| 库外问题拒答 | **正确拒答**（最高相似度 0.3456 < 阈值 0.45） | 越界问题不硬答，转"建议转人工"并写入 `logs/miss_log.jsonl` |
| 单次平均 token | 见 `GET /stats` | "检索 Top-K 拼接" vs "全文塞入"的成本对比待补测 |
| 平均响应延迟 | 见 `GET /stats` | 同上 |
| 纯向量 vs 混合检索 A/B | 待测 | 已内置 `USE_BM25=0` 开关（见下）；当前语料规模下两者均接近 100%，差异不显现，待语料扩充后做对照 |

**对照实验怎么跑**

```bat
set USE_BM25=0
python eval/run_eval.py      :: 纯向量（仅 cosine）对照组
set USE_BM25=1
python eval/run_eval.py      :: 混合检索（默认）
```

> **诚实说明**：100% 来自"2 块语料 + 自建 6 题"的最小样例，不构成效果证明。下一阶段将换入脱敏真实施工规范/交底、评测集扩到 20+ 题后重测，届时数字才有参考意义。

### 已实测的端到端行为（`python demo.py`）

| 问题 | 实际结果 |
|---|---|
| 基坑支护的监测点间距宜控制在多少？ | 命中，返回含 **20m** 并标注来源 |
| 有限空间作业应坚持什么原则？ | 命中，返回**先通风、再检测、后作业** |
| 混凝土外加剂的掺量是多少？（库中无） | 最高相似度 **0.3456 < 阈值 0.45** → **正确拒答**并写入 `logs/miss_log.jsonl` |

---

## 7. 已知限制 / 边界（诚实声明）

- 仓库内示例语料为按通用工程常识改写的**合成文本**，非逐字引用任何现行标准；正式使用须替换为企业真实且已获授权的规范库。
- 拒答阈值当前为 0.45，是占位值，需按真实数据分布标定。
- 向量检索为内存内暴力计算，语料规模到十万级需换成 ANN 索引（pgvector / Milvus / FAISS）。
- 尚未包含：Reranker 精排、多轮对话查询改写、权限与并发控制、评测自动化流水线。
- 全程未接入任何内部或客户机密数据。

---

## 8. 下一步（路线）

接入 Reranker 提升精排 → 多轮对话查询改写 → 用 pgvector 替换本地矩阵做生产化 → 补一套自动化回归评测 → 接入可观测面板（Langfuse）。
