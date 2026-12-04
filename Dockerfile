# =============================================================================
# Stage 1: Build Environment (Compile & install wheels)
# =============================================================================
#FROM python:3.11-slim AS builder
FROM public.ecr.aws/docker/library/python:3.13-slim AS builder

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Ù†ØµØ¨ Ù¾Ú©ÛŒØ¬â€ŒÙ‡Ø§ÛŒ Ø­Ø¯Ø§Ù‚Ù„ÛŒ Ø¨Ø±Ø§ÛŒ Ú©Ø§Ù…Ù¾Ø§ÛŒÙ„ ÙˆØ§Ø¨Ø³ØªÚ¯ÛŒâ€ŒÙ‡Ø§ÛŒ C
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir --user -r requirements.txt

# =============================================================================
# Stage 2: Final Production Runtime Environment
# =============================================================================
#FROM python:3.11-slim AS runtime
FROM public.ecr.aws/docker/library/python:3.13-slim AS runtime

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/home/appuser/.local/bin:$PATH" \
    PYTHONPATH="/app"

# Ø§ÙØ²ÙˆØ¯Ù† Ú©Ø§Ø±Ø¨Ø± ØºÛŒØ± Ø±ÙˆØª Ø¨Ø±Ø§ÛŒ Ø§Ù…Ù†ÛŒØª Ù¾Ø±ÙˆØ¯Ø§Ú©Ø´Ù† (UID 10001)
RUN groupadd -g 10001 appgroup && \
    useradd -u 10001 -g appgroup -s /bin/bash -m appuser && \
    mkdir -p /app/reports && \
    chown -R appuser:appgroup /app/reports



# Ú©Ù¾ÛŒ Ø¨Ø³ØªÙ‡â€ŒÙ‡Ø§ÛŒ Ù¾Ø§ÛŒØªÙˆÙ† Ù†ØµØ¨â€ŒØ´Ø¯Ù‡ Ø§Ø² Ù…Ø±Ø­Ù„Ù‡ Ù‚Ø¨Ù„ Ø¨Ù‡ ÛŒÙˆØ²Ø± Ú©Ø§Ù†ØªÛŒÙ†Ø±
COPY --from=builder /root/.local /home/appuser/.local

# Ú©Ù¾ÛŒ Ú©Ø¯Ù‡Ø§ÛŒ Ù¾Ø±ÙˆÚ˜Ù‡ØŒ Ù…Ø¯Ù„â€ŒÙ‡Ø§ Ùˆ Ú©Ø§Ù†ÙÛŒÚ¯
COPY --chown=appuser:appgroup src/ /app/src/
COPY --chown=appuser:appgroup config/ /app/config/
COPY --chown=appuser:appgroup models/ /app/models/
COPY --chown=appuser:appgroup gunicorn_conf.py /app/gunicorn_conf.py

# Ø³ÙˆØ¦ÛŒÚ† Ø¨Ù‡ Ú©Ø§Ø±Ø¨Ø± Ø§Ù…Ù†
USER appuser

EXPOSE 10000

# Ø³Ù„Ø§Ù…Øªâ€ŒØ³Ù†Ø¬ÛŒ Ø¨ÙˆÙ…ÛŒ Ø¯Ø§Ú©Ø±
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://localhost:' + os.getenv('PORT', '8000') + '/health')" || exit 1

# Ø§Ø¬Ø±Ø§ÛŒ Ø³Ø±ÙˆÛŒØ³ Ø¨Ø§ Gunicorn Ùˆ ÙˆØ±Ú©Ø± Uvicorn
CMD ["gunicorn", "-c", "gunicorn_conf.py", "src.phase4_api:app"]

