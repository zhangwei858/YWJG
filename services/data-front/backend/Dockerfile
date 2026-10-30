# 构建说明（在仓库根目录执行，context 必须为仓库根以包含共享包）：
#   docker build -f services/data-front/backend/Dockerfile \
#     --build-arg SERVICE_NAME=data-front --build-arg VERSION=0.1.0 \
#     -t ywjg-data-front-backend .
# 规范 §4.3：多阶段构建（gcc 等编译工具链只存在于 builder 层）、非 root 运行、
# 固定时区 Asia/Shanghai、HEALTHCHECK、LABEL 元数据、exec 格式 CMD

# ---------- 阶段一：builder —— 依赖安装到独立 prefix /install ----------
FROM python:3.11.9-slim-bookworm AS builder
ARG SERVICE_NAME
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

# gcc/libffi-dev：oracledb/pymssql/cffi 源码兜底编译需要，仅存留于本阶段
RUN apt-get update \
    && apt-get install -y --no-install-recommends gcc libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# 1) 后端共享包 ywjg-common（requirements.txt 以 ywjg-common==0.1.0 锁定版本）
COPY packages/shared-python /tmp/ywjg-common
RUN pip install --prefix=/install /tmp/ywjg-common

# 2) 服务依赖
COPY services/data-front/backend/requirements.txt /tmp/requirements.txt
RUN pip install --prefix=/install -r /tmp/requirements.txt

# ---------- 阶段二：运行层 —— 无编译器 / 非 root / 固定时区 ----------
FROM python:3.11.9-slim-bookworm
ARG SERVICE_NAME
ARG VERSION=0.1.0

LABEL maintainer="ywjg-platform" \
      version="${VERSION}" \
      description="ywjg data-front 服务后端（数据接入 + 跑批调度中心）"

# theirs INFRA-020 叠加：不生成 .pyc（rootfs 只读时字节码写入会静默失败并拖慢冷启动）
ENV TZ=Asia/Shanghai \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone \
    && adduser --disabled-password --gecos "" --shell /usr/sbin/nologin --uid 10001 appuser

WORKDIR /app

# 3) 从 builder 拷贝 site-packages 与入口脚本（两阶段同基础镜像，路径一致）
COPY --from=builder /install /usr/local

# 4) 服务源码 + 迁移脚本（db/migration，启动时由 runner 执行）
COPY services/data-front/backend/src/ ./src/
COPY services/data-front/backend/db/ ./db/

RUN echo "$VERSION" > /app/VERSION \
    && mkdir -p /app/secrets \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8007

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8007/health', timeout=3).status == 200 else 1)"

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8007"]
