"""检索核心纯函数单元测试：RRF 融合与拒答门控，不联网、不依赖建库产物。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402
import retriever  # noqa: E402


def test_rrf_scores_decrease_with_rank():
    fused = retriever.rrf_fuse([["a", "b", "c"]])
    assert fused["a"] > fused["b"] > fused["c"]
    assert abs(fused["a"] - 1 / 61) < 1e-9
    assert abs(fused["b"] - 1 / 62) < 1e-9


def test_rrf_rewards_agreement_between_two_recall_paths():
    # a 只在第一路排第 2，b 两路都召回 → b 的融合分应更高
    fused = retriever.rrf_fuse([["x", "a"], ["b", "x"]])
    assert fused["x"] > fused["a"]
    assert fused["x"] > fused["b"]
    # 两路都召回的 x 得分 = 1/62 + 1/61
    assert abs(fused["x"] - (1 / 62 + 1 / 61)) < 1e-9


def test_rrf_ignores_duplicate_entries():
    fused = retriever.rrf_fuse([["a", "a", "b"]])
    assert abs(fused["a"] - (1 / 61 + 1 / 62)) < 1e-9


def test_rrf_with_empty_orders():
    assert retriever.rrf_fuse([]) == {}
    assert retriever.rrf_fuse([[], []]) == {}


def test_should_refuse_boundary_is_exclusive():
    assert retriever.should_refuse(0.44, threshold=0.45) is True
    assert retriever.should_refuse(0.45, threshold=0.45) is False
    assert retriever.should_refuse(0.90, threshold=0.45) is False
    assert retriever.should_refuse(0.0, threshold=0.45) is True


def test_should_refuse_uses_configured_threshold_by_default():
    assert retriever.should_refuse(config.SIM_THRESHOLD) is False
    assert retriever.should_refuse(config.SIM_THRESHOLD - 0.001) is True
    assert retriever.should_refuse(config.SIM_THRESHOLD + 0.001) is False


def test_strong_keyword_hit_overrides_low_similarity():
    """关键词路强命中时，即使语义相似度低也不该拒答（这是 7.5% 误拒率的修复点）。"""
    assert retriever.should_refuse(0.3618, bm25_top=7.826) is False   # "60W 灯泡"类
    assert retriever.should_refuse(0.4391, bm25_top=9.786) is False


def test_no_keyword_hit_keeps_refusing():
    """向量与关键词都低 → 仍然拒答（越界题必须守住）。"""
    assert retriever.should_refuse(0.2259, bm25_top=1.471) is True
    assert retriever.should_refuse(0.2390, bm25_top=4.149) is True


def test_high_similarity_never_refuses():
    assert retriever.should_refuse(0.90, bm25_top=0.0) is False


def test_bm25_threshold_is_configurable():
    assert retriever.should_refuse(0.40, bm25_top=5.0, bm25_min=6.0) is True
    assert retriever.should_refuse(0.40, bm25_top=5.0, bm25_min=3.0) is False


def test_retriever_module_loads_without_built_index():
    """检索索引应懒加载：单测导入模块时不应要求先跑 ingest.py。"""
    assert hasattr(retriever, "retrieve")
    assert callable(retriever.rrf_fuse)
    assert callable(retriever.should_refuse)
