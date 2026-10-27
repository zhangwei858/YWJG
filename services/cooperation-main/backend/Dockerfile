# 构建说明（在仓库根目录执行，context 必须为仓库根以包含共享包）：
#   docker build -f services/cooperation-main/backend/Dockerfile \\
#     --build-arg SERVICE_NAME=cooperation-main --build-arg VERSION=0.1.0 \\
#     -t ywjg-cooperation-main-backend .
# 多阶段构建（INFRA-020）：gcc 只装进 builder，运行镜像不带编译器；
# 运行期以非 root 用户 app(10001) 执行，配合 compose 的 read_only/cap_drop/no-new-privileges。
FROM python:3.11.9-slim-bookworm AS builder
ARG SERVICE_NAME
ARG VERSION=0.1.0

WORKDIR /build

RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc \
    && rm -rf /var/lib/apt/lists/*

# 1) 后端共享包 ywjg-common（requirements.txt 以 ywjg-common==0.1.0 锁定版本）
COPY packages/shared-python /tmp/ywjg-common
RUN pip install --no-cache-dir --prefix=/install /tmp/ywjg-common

# 2) 服务依赖
COPY services/cooperation-main/backend/requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.11.9-slim-bookworm AS runtime
ARG SERVICE_NAME
ARG VERSION=0.1.0

# 不生成 .pyc：rootfs 只读时字节码写入会静默失败并拖慢冷启动
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app

WORKDIR /app

COPY --from=builder /install /usr/local

# 3) 服务源码 + 迁移脚本（db/migration，启动时由 runner 执行）
COPY services/cooperation-main/backend/src/ ./src/
COPY services/cooperation-main/backend/db/ ./db/

RUN mkdir -p /app/secrets \
    && echo "$VERSION" > /app/VERSION \
    && chown -R app:app /app

USER app

EXPOSE 8001

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8001"]
