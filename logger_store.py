"""调用日志与漏答记录：FDE/交付岗看重可观测。每次问答落 jsonl，漏答单独记。"""
import json
import time
from pathlib import Path
import config


def _ensure():
    Path(config.LOGS_DIR).mkdir(parents=True, exist_ok=True)


def log_call(record):
    _ensure()
    record["ts"] = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(Path(config.LOGS_DIR) / "calls.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def log_miss(question, top_sim):
    _ensure()
    with open(Path(config.LOGS_DIR) / "miss_log.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({
            "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
            "question": question,
            "top_sim": round(top_sim, 4),
        }, ensure_ascii=False) + "\n")


def recent_stats(n=20):
    p = Path(config.LOGS_DIR) / "calls.jsonl"
    if not p.exists():
        return []
    lines = p.read_text(encoding="utf-8").strip().splitlines()[-n:]
    return [json.loads(x) for x in lines]
