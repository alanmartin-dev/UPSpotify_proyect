# Front (Vite + React) para levantarlo junto al backend. Contexto de build: la raíz del repo (..).
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY index.html tsconfig.json vite.config.ts ./
COPY public ./public
COPY src ./src
# Vacío = el front sigue con MockMusicRepository. Con HttpMusicRepository: --build-arg VITE_API_BASE_URL=/
ARG VITE_API_BASE_URL=
RUN if [ -n "$VITE_API_BASE_URL" ]; then export VITE_API_BASE_URL; else unset VITE_API_BASE_URL; fi && npm run build

FROM nginx:1.29-alpine
COPY backend/web/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
