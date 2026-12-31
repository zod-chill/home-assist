# Home Assist frontend — Vite build served by nginx on :8080.
#
# Two stages: node:22-bookworm-slim builds the bundle (tsc + vite),
# nginx:bookworm (Debian) serves it and proxies /api to the backend
# container, so the browser only ever talks to one origin.
FROM node:22-bookworm-slim AS build

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

FROM nginx:bookworm

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 8080
