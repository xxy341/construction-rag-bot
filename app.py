"""FastAPI 后端。启动：  uvicorn app:app --reload --port 8000
接口：
  POST /ask    {"question": "..."}  -> 答案+来源+是否拒答+耗时+token
  GET  /health 健康检查
  GET  /stats  最近调用统计
"""
import time
from fastapi import FastAPI
import retriever
import generator
import logger_store

app = FastAPI(title="施工规范问答机器人 (RAG)")


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/ask")
def ask(body: dict):
    q = (body.get("question") or "").strip()
    if not q:
        return {"error": "question 不能为空"}

    t0 = time.perf_counter()
    hits, meta = retriever.retrieve(q)
    result = generator.ask_with_refuse(q, hits, meta)
    latency_ms = round((time.perf_counter() - t0) * 1000, 1)

    record = {
        "question": q,
        "refused": result["refused"],
        "n_hits": len(result["sources"]),
        "top_vec_sim": result["top_vec_sim"],
        "latency_ms": latency_ms,
        "tokens": result.get("usage"),
    }
    logger_store.log_call(record)
    result["latency_ms"] = latency_ms
    return result


@app.get("/stats")
def stats():
    return {"recent": logger_store.recent_stats(20)}


# 本地手测：python app.py -> 打开 http://127.0.0.1:8000/docs 直接用 Swagger 测 /ask
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
