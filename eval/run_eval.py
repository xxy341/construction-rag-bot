"""评测：只测检索召回命中率（Top-K 检索块里是否含期望答案关键词）。
这是把 README 里"命中率 X%"数字跑出来的脚本。可先测混合检索，再改回纯向量对比。
用法：  python eval/run_eval.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import retriever  # noqa: E402

EVAL_SET = Path(__file__).resolve().parent / "eval_set.json"


def run():
    items = json.loads(EVAL_SET.read_text(encoding="utf-8"))
    hit = 0
    rows = []
    for it in items:
        hits, meta = retriever.retrieve(it["q"])
        joined = "\n".join(h["text"] for h in hits)
        ok = it["expect_contains"] in joined
        hit += ok
        rows.append({"q": it["q"], "expect": it["expect_contains"], "hit": ok,
                     "top_vec_sim": meta["top_vec_sim"], "refused": meta["refused"]})
        print(f"  [{'✓' if ok else '✗'}] {it['q']}  ->  {it['expect_contains']}")

    rate = hit / len(items) if items else 0
    print(f"\n召回命中率 = {hit}/{len(items)} = {rate:.0%}")

    out = Path(__file__).resolve().parent / "report.json"
    out.write_text(json.dumps({"recall": rate, "rows": rows}, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    print(f"明细已存 {out}")


if __name__ == "__main__":
    run()
