# Front (Vite + React): build con Node y se sirve con nginx.
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
# Vacío = datos mock. "/" = backend detrás de este nginx (/api → servicio api)
ARG VITE_API_BASE_URL=
# URL pública para el QR «Únete» (opcional). Vite la lee del entorno al compilar.
ARG VITE_PUBLIC_URL=
RUN if [ -n "$VITE_API_BASE_URL" ]; then export VITE_API_BASE_URL; else unset VITE_API_BASE_URL; fi && npm run build

FROM nginx:1.29-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
