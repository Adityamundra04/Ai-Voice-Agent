# Builds the React dashboard and serves it with Caddy (HTTPS + reverse proxy to the backend).
FROM node:20-alpine AS build
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# Same origin as the API in production
ARG PUBLIC_BASE_URL
ENV VITE_BACKEND_URL=${PUBLIC_BASE_URL}
RUN npm run build

FROM caddy:2-alpine
COPY deploy/Caddyfile /etc/caddy/Caddyfile
COPY --from=build /web/dist /srv
