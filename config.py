"""集中配置：从 .env 读取，业务参数不写死。"""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.deepseek.com")
LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-chat")

EMBED_API_KEY = os.getenv("EMBED_API_KEY", "")
EMBED_BASE_URL = os.getenv("EMBED_BASE_URL", "")
EMBED_MODEL = os.getenv("EMBED_MODEL", "")

CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "500"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "100"))
VECTOR_TOP_K = int(os.getenv("VECTOR_TOP_K", "5"))
RETRIEVE_CANDIDATES = int(os.getenv("RETRIEVE_CANDIDATES", "15"))
SIM_THRESHOLD = float(os.getenv("SIM_THRESHOLD", "0.45"))
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "construction_spec")
# A/B 对照开关：0 = 只用向量召回，1 = 向量 + BM25 混合（默认）
USE_BM25 = os.getenv("USE_BM25", "1") != "0"

RAW_DIR = BASE_DIR / "data" / "raw"
BUILD_DIR = BASE_DIR / "build"
CHROMA_DIR = BUILD_DIR / "chroma"
VECTORS_NPY = BUILD_DIR / "vectors.npy"
CHUNKS_JSON = BUILD_DIR / "chunks.json"
LOGS_DIR = BASE_DIR / "logs"
