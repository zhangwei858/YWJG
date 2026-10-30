# 构建说明（在仓库根目录执行，context 必须为仓库根以包含共享包）：
#   docker build -f services/quota/backend/Dockerfile \
#     --build-arg SERVICE_NAME=quota --build-arg VERSION=0.1.0 \
#     -t ywjg-quota-backend .
# 多阶段构建（INFRA-020 / 规范 §4.3）：gcc 只装进 builder，运行镜像不带编译器；
# 运行期以非 root 用户 app(10001) 执行，配合 compose 的 read_only/cap_drop/no-new-privileges；
# 固定时区 Asia/Shanghai、HEALTHCHECK、LABEL 元数据、exec 格式 CMD。
# （TZ 修复 quota 月切错月问题：DATETIME 均按北京时间存取，容器必须 +08:00）
FROM python:3.11.9-slim-bookworm AS builder
ARG SERVICE_NAME
ARG VERSION=0.1.0

WORKDIR /build

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# 1) 后端共享包 ywjg-common（requirements.txt 以 ywjg-common==0.1.0 锁定版本）
COPY packages/shared-python /tmp/ywjg-common
RUN pip install --prefix=/install /tmp/ywjg-common

# 2) 服务依赖
COPY services/quota/backend/requirements.txt .
RUN pip install --prefix=/install -r requirements.txt

FROM python:3.11.9-slim-bookworm AS runtime
ARG SERVICE_NAME
ARG VERSION=0.1.0

LABEL maintainer="ywjg-platform" \
      version="${VERSION}" \
      description="ywjg quota 服务后端（运营决策中心）"

# 不生成 .pyc：rootfs 只读时字节码写入会静默失败并拖慢冷启动
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    TZ=Asia/Shanghai

RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone \
    && groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app

WORKDIR /app

COPY --from=builder /install /usr/local

# 3) 服务源码 + 迁移脚本（db/migration，启动时由 runner 执行）
COPY services/quota/backend/src/ ./src/
COPY services/quota/backend/db/ ./db/

RUN mkdir -p /app/secrets \
    && echo "$VERSION" > /app/VERSION \
    && chown -R app:app /app

USER app

EXPOSE 8003

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8003/health', timeout=3).status == 200 else 1)"

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8003"]
