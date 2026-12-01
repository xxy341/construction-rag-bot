"""端到端冒烟测试：检索 -> 生成 -> 打印。跑：  python demo.py
这一步会真正调用 DeepSeek，验证整条 RAG 链路。"""
import retriever
import generator

QUESTIONS = [
    "基坑支护的监测点间距宜控制在多少？",
    "有限空间作业应坚持什么原则？",
    "混凝土外加剂的掺量是多少？",  # 库里没有，应触发"拒答"
]

for q in QUESTIONS:
    hits, meta = retriever.retrieve(q)
    res = generator.ask_with_refuse(q, hits, meta)
    print("\n" + "=" * 60)
    print("问题:", q)
    print("拒答:", res["refused"], " 最高相似度:", res["top_vec_sim"])
    print("来源:", res["sources"])
    print("回答:", res["answer"])
