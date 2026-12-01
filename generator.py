"""生成：把检索到的资料拼进 prompt，强制"只依据资料作答 + 标引用编号"。
幻觉控制三件套：约束来源、要求引用、资料不足直接说不知道。"""
from openai import OpenAI
import config
import logger_store

_client = OpenAI(api_key=config.LLM_API_KEY, base_url=config.LLM_BASE_URL)

SYSTEM = "你是建筑施工安全规范助手。只依据【参考资料】作答，逐条给出依据来源编号。资料不足以回答时，明确说「资料未覆盖，建议转人工/查阅正式规范」，不要编造。"


def answer(question, hits):
    context = "\n\n".join(
        f"[{i+1}] 来源:{h['source']}\n{h['text']}" for i, h in enumerate(hits)
    )
    user = f"【参考资料】\n{context}\n\n【问题】\n{question}"
    resp = _client.chat.completions.create(
        model=config.LLM_MODEL,
        messages=[{"role": "system", "content": SYSTEM},
                  {"role": "user", "content": user}],
        temperature=0.2,  # 业务场景要稳定，温度压低
        max_tokens=600,
    )
    usage = resp.usage
    sources = [h["source"] for h in hits]
    return resp.choices[0].message.content, sources, usage


def ask_with_refuse(question, hits, meta):
    """封装：命中→生成；未命中→拒答+记漏答。这就是 FDE 面试最爱问的兜底逻辑。"""
    if meta["refused"]:
        logger_store.log_miss(question, meta["top_vec_sim"])
        return {
            "answer": "资料未覆盖该问题，建议转人工或查阅正式规范条款。",
            "sources": [], "refused": True,
            "top_vec_sim": meta["top_vec_sim"],
        }
    text, sources, usage = answer(question, hits)
    return {
        "answer": text, "sources": sources, "refused": False,
        "usage": {"prompt": usage.prompt_tokens, "completion": usage.completion_tokens},
        "top_vec_sim": meta["top_vec_sim"],
    }
