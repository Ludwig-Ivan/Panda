# ---------- Etapa 1: build ----------
FROM node:22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json* ./
RUN if [ -f package-lock.json ]; then npm ci; else npm install; fi

COPY . .

# Vite incrusta las variables VITE_* al compilar
ARG VITE_API_URL=/api
ENV VITE_API_URL=$VITE_API_URL

RUN npm run build

# ---------- Etapa 2: servidor ----------
FROM nginx:1.27-alpine
<<<<<<< HEAD
COPY nginx.conf /etc/nginx/conf.d/default.conf
=======
COPY nginx.config /etc/nginx/conf.d/default.conf
>>>>>>> b49bd7b7e4907a22dc106c2153213683d7c701d3
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]