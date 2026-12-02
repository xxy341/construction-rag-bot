"""评测：统计「召回命中率」「拒答正确率」「误拒率」，并单独观察「同域未覆盖」边界案例。

用法：  python eval/run_eval.py      （或 run.cmd eval / run.cmd ab）
A/B 对照：run.cmd ab 会依次跑「混合检索」与「纯向量」两组并分别落盘报告。

评测集分三类：
  answerable —— 库中有答案，考察检索是否召回正确片段（命中=Top-K 片段里出现期望关键词）
  refuse     —— 明显越界（写诗/票价），考察是否会硬答（期望拒答）
  edge       —— 同域但库中未覆盖（如施工升降机额定载重量），单独观察，不计入指标

三个指标的区别：
  召回命中率  = 可答题里"Top-K 含期望关键词"的比例        → 衡量检索能力
  拒答正确率  = 越界题里"确实拒答了"的比例              → 衡量是否乱答
  误拒率      = 可答题里"被拒答了（库里明明有）"的比例    → 衡量门控是否过严
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402
import retriever  # noqa: E402

EVAL_SET = Path(__file__).resolve().parent / "eval_set.json"


def run():
    data = json.loads(EVAL_SET.read_text(encoding="utf-8"))
    answerable = data["answerable"]
    refusable = data["refuse"]
    edge = data.get("edge", [])

    rows = []
    hit = 0
    false_refuse = 0
    for it in answerable:
        hits, meta = retriever.retrieve(it["q"])
        joined = "\n".join(h["text"] for h in hits)
        ok = it["expect_contains"] in joined
        hit += ok
        if meta["refused"]:
            false_refuse += 1
            flag = "误拒"
        else:
            flag = ""
        rows.append({"type": "answer", "q": it["q"], "expect": it["expect_contains"],
                     "hit": ok, "refused": meta["refused"], "top_vec_sim": meta["top_vec_sim"],
                     "bm25_top": meta.get("bm25_top", 0.0), "flag": flag})
        print(f"  [{'OK' if ok else 'NG'}]{flag} {it['q']}  ->  {it['expect_contains']}"
              f"  (sim={meta['top_vec_sim']}, bm25={meta.get('bm25_top', 0.0)})")

    refuse_ok = 0
    for it in refusable:
        _hits, meta = retriever.retrieve(it["q"])
        ok = bool(meta["refused"])
        refuse_ok += ok
        rows.append({"type": "refuse", "q": it["q"], "hit": ok, "refused": meta["refused"],
                     "top_vec_sim": meta["top_vec_sim"], "bm25_top": meta.get("bm25_top", 0.0)})
        print(f"  [{'OK' if ok else 'NG'}][越界] {it['q']}  ->  期望拒答，"
              f"sim={meta['top_vec_sim']}, bm25={meta.get('bm25_top', 0.0)}")

    edge_refused = 0
    for it in edge:
        _hits, meta = retriever.retrieve(it["q"])
        ok = bool(meta["refused"])
        edge_refused += ok
        rows.append({"type": "edge", "q": it["q"], "hit": ok, "note": it.get("note", ""),
                     "refused": meta["refused"], "top_vec_sim": meta["top_vec_sim"],
                     "bm25_top": meta.get("bm25_top", 0.0)})
        print(f"  [EDGE] {it['q']}  ->  sim={meta['top_vec_sim']}, "
              f"bm25={meta.get('bm25_top', 0.0)}，"
              f"{'已拒答' if ok else '未拒答（阈值型拒答的已知短板）'}")

    n_a = len(answerable)
    recall = hit / n_a if n_a else 0
    refuse_rate = refuse_ok / len(refusable) if refusable else 0
    false_refuse_rate = false_refuse / n_a if n_a else 0
    mode = "hybrid" if config.USE_BM25 else "vector_only"

    print(f"\n模式 = {mode}")
    print(f"召回命中率 = {hit}/{n_a} = {recall:.1%}")
    print(f"拒答正确率 = {refuse_ok}/{len(refusable)} = {refuse_rate:.1%}")
    print(f"误拒率     = {false_refuse}/{n_a} = {false_refuse_rate:.1%}"
          f"   (库里明明有答案却拒答)")
    print(f"边界案例（不计入指标）已拒答 {edge_refused}/{len(edge)}")

    # 报告按模式自动命名，跑几次就留几份，A/B 对照不用手动复制
    out_dir = Path(__file__).resolve().parent
    payload = {
        "mode": mode,
        "recall": recall,
        "refuse_rate": refuse_rate,
        "false_refuse_rate": false_refuse_rate,
        "edge_refused": edge_refused,
        "n_answerable": n_a,
        "n_refusable": len(refusable),
        "n_edge": len(edge),
        "rows": rows,
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    out = out_dir / f"report_{mode}.json"
    out.write_text(text, encoding="utf-8")
    (out_dir / "report.json").write_text(text, encoding="utf-8")  # 始终保留最新一份
    print(f"明细已存 {out}")


if __name__ == "__main__":
    run()
