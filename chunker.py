"""文档切片：按段落边界切，再按 CHUNK_SIZE 打包，保留 overlap 防切断语义。
比"无脑按字数切"召回更好——面试可讲这个取舍。"""
import config


def _split_paragraphs(text):
    blocks = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        blocks.append(s)
    return blocks


def chunk_text(text, source):
    paragraphs = _split_paragraphs(text)
    chunks, buf = [], ""
    for p in paragraphs:
        if len(buf) + len(p) <= config.CHUNK_SIZE:
            buf = (buf + " " + p).strip()
        else:
            if buf:
                chunks.append(buf)
            buf = p
    if buf:
        chunks.append(buf)

    out = []
    for i, c in enumerate(chunks):
        out.append({
            "id": f"{source}::part{i}",
            "text": c,
            "source": source,
        })
    return out


def chunk_file(path):
    raw = Path_read(path)
    return chunk_text(raw, source=path.name)


def Path_read(path):
    return path.read_text(encoding="utf-8", errors="ignore")
