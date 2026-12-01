"""文档切片：优先按段落边界切，再按 CHUNK_SIZE 打包；超长段落单独按字符切分并保留 overlap。

取舍说明（面试可讲）：段落级切分比"无脑按字数切"召回更准，因为规范条文天然按条/按节成段；
只有当单段超过 CHUNK_SIZE 时才退化为字符切分，并用 overlap 防止把一条规则的语义切成两半。
"""
import config


def _split_paragraphs(text):
    blocks = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        blocks.append(s)
    return blocks


def _split_long(text, size, overlap):
    """超长段落按字符滑窗切分，相邻块保留 overlap 字符。"""
    if len(text) <= size:
        return [text]
    step = max(1, size - overlap)
    pieces = []
    start = 0
    while start < len(text):
        piece = text[start:start + size]
        if piece.strip():
            pieces.append(piece)
        if start + size >= len(text):
            break
        start += step
    return pieces


def chunk_text(text, source):
    chunks, buf = [], ""
    for p in _split_paragraphs(text):
        if len(p) > config.CHUNK_SIZE:
            # 超长段落单独切，不与相邻段落混装，避免超长块稀释向量语义
            if buf:
                chunks.append(buf)
                buf = ""
            chunks.extend(_split_long(p, config.CHUNK_SIZE, config.CHUNK_OVERLAP))
            continue
        if len(buf) + len(p) <= config.CHUNK_SIZE:
            buf = (buf + " " + p).strip()
        else:
            if buf:
                chunks.append(buf)
            buf = p
    if buf:
        chunks.append(buf)

    return [
        {"id": f"{source}::part{i}", "text": c, "source": source}
        for i, c in enumerate(chunks)
    ]


def chunk_file(path):
    raw = path.read_text(encoding="utf-8", errors="ignore")
    return chunk_text(raw, source=path.name)
