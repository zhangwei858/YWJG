# 构建说明（在仓库根目录执行，context 必须为仓库根以包含共享包）：
#   docker build -f services/cooperation-main/backend/Dockerfile \\
#     --build-arg SERVICE_NAME=cooperation-main --build-arg VERSION=0.1.0 \\
#     -t ywjg-cooperation-main-backend .
FROM python:3.11-slim
ARG SERVICE_NAME
ARG VERSION=0.1.0

WORKDIR /app

RUN apt-get update && apt-get install -y gcc && rm -rf /var/lib/apt/lists/*

# 1) 后端共享包 ywjg-common（requirements.txt 以 ywjg-common==0.1.0 锁定版本）
COPY packages/shared-python /tmp/ywjg-common
RUN pip install --no-cache-dir /tmp/ywjg-common

# 2) 服务依赖
COPY services/cooperation-main/backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 3) 服务源码 + 迁移脚本（db/migration，启动时由 runner 执行）
COPY services/cooperation-main/backend/src/ ./src/
COPY services/cooperation-main/backend/db/ ./db/

RUN mkdir -p /app/secrets
RUN echo "$VERSION" > /app/VERSION

EXPOSE 8001

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8001"]
