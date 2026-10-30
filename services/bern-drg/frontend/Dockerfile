# 前端构建（npm workspaces：构建上下文为仓库根目录）
# docker-compose 中 context 需为 ../..，本文件路径 services/bern-drg/frontend/Dockerfile
FROM node:20.18.0-alpine AS build

WORKDIR /app

# 1) 先复制全部 workspace 清单（npm ci 校验 lockfile 需要）
COPY package.json package-lock.json ./
COPY packages/shared/package.json packages/shared/
COPY services/cooperation-main/frontend/package.json services/cooperation-main/frontend/
COPY services/uaca-pre/frontend/package.json services/uaca-pre/frontend/
COPY services/quota/frontend/package.json services/quota/frontend/
COPY services/administration/frontend/package.json services/administration/frontend/
COPY services/bern-drg/frontend/package.json services/bern-drg/frontend/
COPY services/data-front/frontend/package.json services/data-front/frontend/

# 2) 只安装本 workspace 的依赖（含 @ywjg/shared 链接）
RUN npm ci --workspace services/bern-drg/frontend

# 3) 复制源码（共享包 + 本服务）并构建
COPY packages/shared packages/shared
COPY services/bern-drg/frontend services/bern-drg/frontend
# 部署子路径（统一网关传 /drg/；默认 '/' 适用独立端口部署）
ARG VITE_BASE=/
ARG APP_VERSION=0.1.0
ENV VITE_BASE=$VITE_BASE
ENV VITE_APP_VERSION=$APP_VERSION
RUN npm run build --workspace services/bern-drg/frontend

# ---------- 运行层：nginx 非 root + 固定时区 + 健康检查（INFRA-020 / 规范 §4.3） ----------
FROM nginx:1.25.5-alpine
ARG VERSION=0.1.0

LABEL maintainer="ywjg-platform" \
      version="${VERSION}" \
      description="ywjg bern-drg 服务前端（静态资源 + 反向代理）"

ENV TZ=Asia/Shanghai

COPY --from=build /app/services/bern-drg/frontend/dist /usr/share/nginx/html
COPY services/bern-drg/frontend/nginx.conf /etc/nginx/conf.d/default.conf

# 非 root 运行（INFRA-020）：官方镜像默认 root master。把 pid 指到可写的 /tmp，
# 静态资源/缓存目录交给 nginx 用户，随后 USER nginx（端口 3006 非特权，无需额外 capability）。
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone \
    && sed -i -e '/^user /d' -e 's|^pid .*|pid /tmp/nginx.pid;|' /etc/nginx/nginx.conf \
    && chown -R nginx:nginx /var/cache/nginx /usr/share/nginx/html /etc/nginx/conf.d

USER nginx

EXPOSE 3006

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD wget -q --spider http://127.0.0.1:3006/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
