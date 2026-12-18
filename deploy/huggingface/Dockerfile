# SENTINEL AI for a free Hugging Face Space. The disk is wiped on every restart, so the results travel inside the image as
# bundle.zip and are put back at start; users and result records live in the external database (SENTINEL_DATABASE_URL).
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY --from=web /web/dist ./static
COPY bundle.zip /app/bundle.zip
ENV SENTINEL_STATIC_DIR=/app/static SENTINEL_DATA_DIR=/data SENTINEL_BOOTSTRAP_ENABLED=false PYTHONUNBUFFERED=1
RUN useradd --create-home --uid 1000 app && mkdir /data && chown app /data
USER app
EXPOSE 7860
# Spaces put one proxy in front of the app, so its client addresses are the real ones for the rate limits.
CMD ["sh", "-c", "python -m app.bundle ensure /app/bundle.zip && exec uvicorn app.main:app --host 0.0.0.0 --port 7860 --proxy-headers --forwarded-allow-ips '*'"]
