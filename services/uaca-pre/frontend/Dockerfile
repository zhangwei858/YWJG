# 前端构建（npm workspaces：构建上下文为仓库根目录）
# docker-compose 中 context 需为 ../..，本文件路径 services/uaca-pre/frontend/Dockerfile
# 规范 §4.3：多阶段构建、运行层非 root、固定时区 Asia/Shanghai、HEALTHCHECK、LABEL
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
RUN npm ci --workspace services/uaca-pre/frontend

# 3) 复制源码（共享包 + 本服务）并构建
COPY packages/shared packages/shared
COPY services/uaca-pre/frontend services/uaca-pre/frontend
# 部署子路径（统一网关传 /uaca/；默认 '/' 适用独立端口部署）
ARG VITE_BASE=/
ARG APP_VERSION=0.1.0
ENV VITE_BASE=$VITE_BASE
ENV VITE_APP_VERSION=$APP_VERSION
RUN npm run build --workspace services/uaca-pre/frontend

# ---------- 运行层：nginx 非 root + 固定时区 + 健康检查 ----------
FROM nginx:1.25.5-alpine
ARG VERSION=0.1.0

LABEL maintainer="ywjg-platform" \
      version="${VERSION}" \
      description="ywjg uaca-pre 服务前端（静态资源 + 反向代理）"

ENV TZ=Asia/Shanghai

COPY --from=build /app/services/uaca-pre/frontend/dist /usr/share/nginx/html
COPY services/uaca-pre/frontend/nginx.conf /etc/nginx/conf.d/default.conf

# 非 root：nginx 主进程以 nginx 用户运行（监听 3002 > 1024，无需 root 绑端口）；
# 授予 pid(/run)、缓存、日志、静态资源与配置目录属主
RUN ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone \
    && mkdir -p /var/cache/nginx /var/log/nginx \
    && chown -R nginx:nginx /var/cache/nginx /var/log/nginx /run \
        /usr/share/nginx/html /etc/nginx/conf.d

USER nginx

EXPOSE 3002

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD wget -q --spider http://127.0.0.1:3002/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
