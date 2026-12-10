# 默认用 DaoCloud 镜像，绕开连不上 Docker Hub 的机器。
# 想回官方只改这一行：docker.io/library/python:3.13-slim
ARG BUILD_FROM=docker.m.daocloud.io/library/python:3.13-slim
FROM ${BUILD_FROM}

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple \
    PORT=8101 \
    DB_PATH=/data/recipes.db \
    MEDIA_DIR=/data/media \
    STATIC_DIR=/app/static

WORKDIR /app

# 先只拷依赖清单，改业务代码时不会重复装 pip 包
COPY backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY backend /app/backend
# 前端产物由 pack-addon.sh 从 frontend/dist 拷过来；镜像里不在 HA 上跑 node
COPY frontend/dist /app/static

EXPOSE 8101

CMD ["python", "/app/backend/app.py"]
