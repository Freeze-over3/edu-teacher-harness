# 校内中心镜像。
#
# 构建上下文是 services/center（见 infra/docker/compose.yaml），因此这里只拷
# 应用代码与依赖清单，不带上测试与本地虚拟环境（.dockerignore 负责排除）。
#
# 进程以非 root 运行；数据目录 /data 是唯一需要持久化的位置（SQLite）。

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    EDU_DATA_DIR=/data \
    EDU_PORT=8800 \
    EDU_HOST=0.0.0.0

WORKDIR /app

COPY pyproject.toml ./
COPY app ./app

RUN pip install --no-cache-dir . \
 && useradd --uid 10001 --create-home app \
 && mkdir -p /data \
 && chown -R app:app /data /app

USER app
EXPOSE 8800
VOLUME ["/data"]

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8800/api/health', timeout=2).status == 200 else 1)"

CMD ["python", "-m", "uvicorn", "app.asgi:app", "--host", "0.0.0.0", "--port", "8800"]
