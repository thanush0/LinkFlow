# ─────────────────────────────────────────────────────────────────────────────
# LinkView007 – Dockerfile
# Multi-stage build for a lean production image.
# ─────────────────────────────────────────────────────────────────────────────

# ── Stage 1: build / dependency install ──────────────────────────────────────
FROM python:3.12-slim AS builder

WORKDIR /build

# System deps needed to compile lxml / aiohttp C extensions
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libxml2-dev \
    libxslt-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --prefix=/install --no-cache-dir -r requirements.txt


# ── Stage 2: runtime image ────────────────────────────────────────────────────
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/install/bin:$PATH" \
    PYTHONPATH="/install/lib/python3.12/site-packages"

# Runtime system libraries
RUN apt-get update && apt-get install -y --no-install-recommends \
    libxml2 \
    libxslt1.1 \
    && rm -rf /var/lib/apt/lists/*

# Non-root user for security
RUN useradd -m -u 1000 botuser

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /install /install

# Copy application source
COPY . .

# Create required directories and fix ownership
RUN mkdir -p data logs /tmp/linkview007 \
    && chown -R botuser:botuser /app /tmp/linkview007

USER botuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

CMD ["python", "main.py"]
