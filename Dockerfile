# ================================================================
# BilletiX — Dockerfile (Production)
# Multi-stage build: smaller final image
# ================================================================

# ─── Stage 1: Builder ────────────────────────────────────────
FROM python:3.12-slim AS builder

WORKDIR /build

# System deps for building Python packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Python deps to a virtual env
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir \
        django==5.0.6 \
        djangorestframework==3.15.2 \
        django-cors-headers==4.3.1 \
        channels==4.1.0 \
        python-decouple==3.8 \
        whitenoise==6.7.0 \
        gunicorn==22.0.0 \
        psycopg2-binary==2.9.9 \
        Pillow==10.3.0 \
        qrcode==7.4.2 \
        openpyxl==3.1.2 \
        redis==5.0.4 \
        celery==5.4.0 \
        channels_redis==4.2.0

# ─── Stage 2: Production ────────────────────────────────────
FROM python:3.12-slim

# Labels
LABEL maintainer="BilletiX Team <tech@billetix.ma>"
LABEL version="2.4"
LABEL description="BilletiX — Billetterie événementielle premium"

WORKDIR /app

# Non-root user for security
RUN groupadd -r billetix && useradd -r -g billetix billetix

# System runtime deps only
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy virtual env from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy application code
COPY --chown=billetix:billetix . .

# Create necessary directories
RUN mkdir -p /app/media /app/staticfiles /app/logs && \
    chown -R billetix:billetix /app

# Collect static files
RUN python manage.py collectstatic --noinput --settings=billetix.settings 2>/dev/null || true

# Switch to non-root user
USER billetix

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/stats/ || exit 1

# Expose port
EXPOSE 8000

# Entrypoint
CMD ["gunicorn", "billetix.wsgi", \
     "--bind", "0.0.0.0:8000", \
     "--workers", "3", \
     "--worker-class", "sync", \
     "--timeout", "120", \
     "--keep-alive", "5", \
     "--log-level", "info", \
     "--access-logfile", "/app/logs/access.log", \
     "--error-logfile", "/app/logs/error.log"]
