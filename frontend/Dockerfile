
# ---------- Etapa 1: build ----------
FROM node:22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json* ./
RUN if [ -f package-lock.json ]; then npm ci; else npm install; fi

COPY . .

# Variable pública del frontend
# /api/v1 relativo: las llamadas pasan por el proxy de nginx (mismo origen).
ARG VITE_API_URL=/api/v1
ENV VITE_API_URL=$VITE_API_URL

RUN npm run build

# ---------- Etapa 2: servidor ----------
FROM nginx:1.27-alpine

# Instalar envsubst
RUN apk add --no-cache gettext

# Copiar plantilla de Nginx
COPY nginx.config.template /etc/nginx/templates/default.conf.template

# Copiar frontend compilado
COPY --from=build /app/dist /usr/share/nginx/html

# Valores por defecto para local; en Render se definen como variables de entorno.
ENV PORT=80 \
    API_UPSTREAM=http://host.docker.internal:8000 \
    VISION_API_KEY=

EXPOSE 80

# Generar configuración e iniciar Nginx
CMD ["/bin/sh", "-c", "envsubst '${PORT} ${API_UPSTREAM} ${VISION_API_KEY}' < /etc/nginx/templates/default.conf.template > /etc/nginx/conf.d/default.conf && exec nginx -g 'daemon off;'"]
