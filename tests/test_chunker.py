"""切片逻辑单元测试：不联网、不依赖建库产物。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import chunker  # noqa: E402
import config  # noqa: E402


def test_chunk_text_packs_paragraphs_into_one_chunk():
    text = "第一条要求。\n第二条要求。\n第三条要求。"
    out = chunker.chunk_text(text, "t.md")
    assert len(out) == 1
    assert out[0]["id"] == "t.md::part0"
    assert out[0]["source"] == "t.md"
    for part in ("第一条要求。", "第二条要求。", "第三条要求。"):
        assert part in out[0]["text"]


def test_chunk_text_keeps_every_paragraph():
    text = "\n".join(f"第{i}条要求。" for i in range(1, 40))
    out = chunker.chunk_text(text, "t.md")
    joined = "".join(c["text"] for c in out)
    for i in range(1, 40):
        assert f"第{i}条要求。" in joined


def test_chunk_text_splits_oversized_paragraph_with_overlap():
    long_p = "测" * (config.CHUNK_SIZE * 2)
    out = chunker.chunk_text(long_p, "t.md")
    assert len(out) >= 2
    for c in out:
        assert len(c["text"]) <= config.CHUNK_SIZE


def test_overlap_is_actually_applied_between_pieces():
    long_p = "".join(str(i % 10) for i in range(config.CHUNK_SIZE * 2))
    out = chunker.chunk_text(long_p, "t.md")
    assert len(out) >= 2
    tail = out[0]["text"][-config.CHUNK_OVERLAP:]
    head = out[1]["text"][:config.CHUNK_OVERLAP]
    assert tail == head


def test_empty_text_produces_no_chunks():
    assert chunker.chunk_text("", "t.md") == []
    assert chunker.chunk_text("   \n\n  \n", "t.md") == []


def test_chunk_ids_are_unique_and_stable():
    text = "\n".join(f"第{i}条要求。" for i in range(1, 60))
    out = chunker.chunk_text(text, "t.md")
    ids = [c["id"] for c in out]
    assert len(ids) == len(set(ids))
    assert ids == [f"t.md::part{i}" for i in range(len(out))]


def test_chunk_file_reads_from_disk(tmp_path):
    p = tmp_path / "spec.md"
    p.write_text("基坑监测点间距宜控制在 20m 以内。\n高处作业指 2m 及以上。", encoding="utf-8")
    out = chunker.chunk_file(p)
    assert out and out[0]["source"] == "spec.md"
    assert "20m" in out[0]["text"]
