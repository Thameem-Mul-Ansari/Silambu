FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
# Build with --build-arg LIVE=1 to add the browser that DATA_MODE=live needs.
ARG LIVE=0
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PLAYWRIGHT_BROWSERS_PATH=/opt/browsers
WORKDIR /srv/backend
COPY backend/requirements.txt backend/requirements-live.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
 && if [ "$LIVE" = "1" ]; then pip install --no-cache-dir -r requirements-live.txt && playwright install --with-deps chromium; fi
COPY backend/app ./app
COPY --from=web /web/dist /srv/frontend/dist
RUN useradd --create-home silambu && mkdir /data && chown silambu /data
USER silambu
EXPOSE 8000
HEALTHCHECK --interval=15s --start-period=40s CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/api/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
