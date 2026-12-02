#!/usr/bin/env bash
# 统一脚本入口（Linux / macOS）：自动切到项目目录并激活虚拟环境。
# 用法：  ./run.sh <任务>
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d ".venv" ]; then
    echo "[!] 未找到 .venv 虚拟环境，请先执行:  python3 -m venv .venv"
    exit 1
fi
# shellcheck disable=SC1091
source .venv/bin/activate

TASK="${1:-help}"
[ $# -gt 0 ] && shift || true

case "$TASK" in
    ingest) python ingest.py ;;
    eval)   python eval/run_eval.py ;;
    ab)
        echo "=== 组 A：混合检索（向量 + BM25）==="
        python eval/run_eval.py
        cp eval/report.json eval/report_hybrid.json
        echo
        echo "=== 组 B：纯向量对照（USE_BM25=0）==="
        USE_BM25=0 python eval/run_eval.py
        cp eval/report.json eval/report_vector_only.json
        echo "两份报告已保存：eval/report_hybrid.json / eval/report_vector_only.json"
        ;;
    vector) USE_BM25=0 python eval/run_eval.py && cp eval/report.json eval/report_vector_only.json ;;
    test)   python -m pytest -q ;;
    demo)   python demo.py "$@" ;;
    serve)  python -m uvicorn app:app --host 127.0.0.1 --port 8000 ;;
    *)
        echo "可用任务：ingest / eval / ab / vector / test / demo / serve"
        ;;
esac
