# Multi-stage Dockerfile for hosting ArchDraft Studio on a single port (FastAPI + React SPA)
FROM node:20-slim AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
WORKDIR /app/backend

# Install runtime libs for PyMuPDF / Pillow / ReportLab
RUN apt-get update && apt-get install -y --no-install-recommends \
    libcairo2 libfreetype6 libjpeg62-turbo zlib1g && \
    rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
COPY --from=frontend-builder /app/frontend/dist /app/frontend/dist

ENV PORT=8000
EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
