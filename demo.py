"""端到端冒烟测试：检索 -> 生成 -> 打印。

用法：
    python demo.py                      # 跑内置的 3 个问题（含 1 个应被拒答的越界题）
    python demo.py "你的问题" "另一个问题"   # 跑自定义问题（录 demo 视频时用）
"""
import sys

import retriever
import generator

DEFAULT_QUESTIONS = [
    "基坑支护的监测点间距宜控制在多少？",
    "有限空间作业应坚持什么原则？",
    "塔吊最高处风速大于多少时不得进行降爬升套架作业？",
    "施工现场重复接地电阻不应大于多少欧姆？",
    "混凝土外加剂的掺量是多少？",  # 库里没有，应触发"拒答"
]


def main():
    questions = sys.argv[1:] or DEFAULT_QUESTIONS
    for q in questions:
        hits, meta = retriever.retrieve(q)
        res = generator.ask_with_refuse(q, hits, meta)
        print("\n" + "=" * 60)
        print("问题:", q)
        print("拒答:", res["refused"], " 最高相似度:", res["top_vec_sim"])
        print("来源:", res["sources"])
        print("回答:", res["answer"])


if __name__ == "__main__":
    main()
