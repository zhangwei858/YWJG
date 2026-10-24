# 前端构建（npm workspaces：构建上下文为仓库根目录）
# docker-compose 中 context 需为 ../..，本文件路径 services/cooperation-main/frontend/Dockerfile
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
RUN npm ci --workspace services/cooperation-main/frontend

# 3) 复制源码（共享包 + 本服务）并构建
COPY packages/shared packages/shared
COPY services/cooperation-main/frontend services/cooperation-main/frontend
# 部署子路径（统一网关下门户走根路径 '/'；保留 VITE_BASE 以适配反代前缀场景）
ARG VITE_BASE=/
ARG APP_VERSION=0.1.0
ENV VITE_BASE=$VITE_BASE
ENV VITE_APP_VERSION=$APP_VERSION
RUN npm run build --workspace services/cooperation-main/frontend

FROM nginx:1.25.5-alpine
COPY --from=build /app/services/cooperation-main/frontend/dist /usr/share/nginx/html
COPY services/cooperation-main/frontend/nginx.conf /etc/nginx/conf.d/default.conf
# 非 root 运行（INFRA-020）：官方镜像默认 root master。把 pid 指到可写的 /tmp，
# 静态资源/缓存目录交给 nginx 用户，随后 USER nginx（端口 3001 非特权，无需额外 capability）。
RUN sed -i -e '/^user /d' -e 's|^pid .*|pid /tmp/nginx.pid;|' /etc/nginx/nginx.conf \
    && chown -R nginx:nginx /var/cache/nginx /usr/share/nginx/html /etc/nginx/conf.d
USER nginx
EXPOSE 3001
CMD ["nginx", "-g", "daemon off;"]
