# 语法提示：用 python:3.12-slim（wheel 覆盖比 3.13 更全，chroma/numpy 等依赖更稳）
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Asia/Shanghai

WORKDIR /app

# 依赖单独一层：只改业务代码时不必重装依赖，镜像层可复用
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

# 健康检查：容器编排能据此判断服务是否真正可用
HEALTHCHECK --interval=30s --timeout=3s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/health').read()" || exit 1

# .env 不进镜像（见 .dockerignore），密钥一律由运行环境注入
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
