"""Embedding 封装：走托管 API（OpenAI 兼容）。CPU 环境不在本地跑向量模型。"""
from openai import OpenAI
import config

_client = OpenAI(api_key=config.EMBED_API_KEY, base_url=config.EMBED_BASE_URL)


def embed(texts):
    """输入字符串列表，返回等长的向量列表。批量调用省时间。"""
    if isinstance(texts, str):
        texts = [texts]
    resp = _client.embeddings.create(model=config.EMBED_MODEL, input=texts)
    return [d.embedding for d in resp.data]


def embed_one(text):
    return embed([text])[0]


if __name__ == "__main__":
    v = embed_one("基坑支护监测点间距要求")
    print("dim =", len(v))  # 自检：能拿到非空向量即通
