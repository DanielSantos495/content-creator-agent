# Panel + agente en un solo contenedor (Railway). Los datos viven en el volumen montado en /data.
FROM node:22-bookworm-slim AS web
WORKDIR /app/panel/web
COPY panel/web/package.json panel/web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY panel/web/ ./
RUN npm run build

FROM node:22-bookworm-slim AS node

FROM python:3.13-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TZ=America/Bogota \
    PANEL_NUBE=1 PANEL_HOST=0.0.0.0 \
    PANEL_DB=/data/agente.db PANEL_NICHO=/data/nichos/peludos-es.yaml PANEL_SALIDA=/data/salida
RUN apt-get update && apt-get install -y --no-install-recommends tzdata && rm -rf /var/lib/apt/lists/*
# Node para renderizar los slides (visual/, satori + sharp)
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY visual/package.json visual/package-lock.json visual/
RUN cd visual && npm ci --no-audit --no-fund && npm cache clean --force
COPY . .
COPY --from=web /app/panel/web/dist panel/web/dist

EXPOSE 8080
CMD ["python", "-m", "panel"]
