"""防呆测试：确保仓库里不会出现 API Key。

扫描 git 跟踪的文件（若不在 git 环境中则退回目录扫描），
一旦出现 OpenAI/DeepSeek 风格（sk-xxx）或智谱风格（32位hex.16位base64）的
密钥形态字符串即判定失败。本地 .env 被 .gitignore 忽略，天然不在扫描范围内。
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# sk-开头的长串，或 智谱 的 "32位hex.16位base64" 形态
SECRET_PAT = re.compile(r"sk-[A-Za-z0-9_\-]{16,}|[0-9a-fA-F]{32}\.[A-Za-z0-9+/=]{16,}")

EXCLUDE_DIRS = {".git", ".venv", "venv", "__pycache__", "build", "logs", ".pytest_cache"}
EXCLUDE_FILES = {".env"}  # 本地密钥文件，已被 gitignore，不参与扫描


def tracked_files():
    try:
        out = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
        )
        files = [l.strip() for l in out.stdout.splitlines() if l.strip()]
        if files:
            return files
    except Exception:
        pass
    # 退化方案：目录扫描
    files = []
    for p in ROOT.rglob("*"):
        if not p.is_file():
            continue
        if any(part in EXCLUDE_DIRS for part in p.parts):
            continue
        if p.name in EXCLUDE_FILES:
            continue
        files.append(str(p.relative_to(ROOT)).replace("\\", "/"))
    return files


def test_no_secret_in_repo():
    hits = []
    for rel in tracked_files():
        p = ROOT / rel
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for m in SECRET_PAT.finditer(text):
            # 只报告位置，不打印内容
            line_no = text[: m.start()].count("\n") + 1
            hits.append(f"{rel}:{line_no}")
    assert not hits, "检测到疑似密钥（已隐藏内容），请检查并移出仓库: " + ", ".join(hits)


def test_env_example_contains_only_placeholder():
    """模板文件里不能出现真实密钥。"""
    p = ROOT / ".env.example"
    if not p.exists():
        return
    text = p.read_text(encoding="utf-8")
    for line in text.splitlines():
        if "KEY=" not in line:
            continue
        value = line.split("=", 1)[1].strip()
        if not value:
            continue
        assert SECRET_PAT.search(value) is None, ".env.example 中出现疑似真实密钥"


if __name__ == "__main__":
    files = tracked_files()
    print(f"扫描 {len(files)} 个跟踪文件")
    sys.exit(0 if not test_no_secret_in_repo() else 1)
