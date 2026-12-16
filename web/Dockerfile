FROM node:22-alpine AS construir
WORKDIR /app
COPY package.json package-lock.json* ./
# npm ci instala exatamente o que está no package-lock.json (sem ele, cai no install comum).
RUN if [ -f package-lock.json ]; then npm ci --no-audit --no-fund; else npm install --no-audit --no-fund; fi
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY nginx-cabecalhos.conf /etc/nginx/vantia/cabecalhos.conf
COPY --from=construir /app/dist /usr/share/nginx/html
EXPOSE 80
