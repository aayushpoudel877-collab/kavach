# --- build the page ---
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# --- API + models ---
FROM python:3.11-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PYTHONIOENCODING=utf-8 \
    KAVACH_DB=/data/kavach.db KAVACH_STATIC=/app/frontend/dist
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
WORKDIR /app/backend
RUN pip install torch==2.16.* torchvision --index-url https://download.pytorch.org/whl/cpu
COPY backend/requirements.txt .
RUN pip install -r requirements.txt
COPY backend/ ./
# use models from the build context if present, otherwise download the released ones
RUN python scripts/fetch_models.py
COPY --from=web /web/dist /app/frontend/dist
RUN useradd -m kavach && mkdir /data && chown -R kavach /data /app/backend/models
USER kavach
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')"
CMD ["uvicorn", "kavach.app:app", "--host", "0.0.0.0", "--port", "8000"]
