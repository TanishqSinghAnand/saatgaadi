# Disaster OS command centre: static build served by unprivileged nginx, which also proxies
# /api (REST + WebSocket) and /health to the API container. Build from the repository root:
#   docker build -f apps/command-center/Dockerfile -t disaster-os-web .
FROM node:22-alpine AS build
WORKDIR /repo
COPY package.json package-lock.json ./
COPY packages/config/package.json packages/config/
COPY packages/shared/package.json packages/shared/
COPY apps/command-center/package.json apps/command-center/
RUN npm ci --no-audit --no-fund
COPY packages ./packages
COPY data ./data
COPY apps/command-center ./apps/command-center
# Leave VITE_API_URL empty to call the API on the same origin (through this nginx).
ARG VITE_API_URL=""
ENV VITE_API_URL=${VITE_API_URL}
RUN npm run build -w @disaster-os/command-center

FROM nginxinc/nginx-unprivileged:1.27-alpine
COPY apps/command-center/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /repo/apps/command-center/dist /usr/share/nginx/html
EXPOSE 8080
