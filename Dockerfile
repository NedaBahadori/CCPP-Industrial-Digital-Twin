# =============================================================================
# Stage 1: Build Environment (Compile & install wheels)
# =============================================================================
#FROM python:3.11-slim AS builder
FROM public.ecr.aws/docker/library/python:3.13-slim AS builder

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# نصب پکیج‌های حداقلی برای کامپایل وابستگی‌های C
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

# افزودن کاربر غیر روت برای امنیت پروداکشن (UID 10001)
RUN groupadd -g 10001 appgroup && \
    useradd -u 10001 -g appgroup -s /bin/bash -m appuser && \
    mkdir -p /app/reports && \
    chown -R appuser:appgroup /app/reports



# کپی بسته‌های پایتون نصب‌شده از مرحله قبل به یوزر کانتینر
COPY --from=builder /root/.local /home/appuser/.local

# کپی کدهای پروژه، مدل‌ها و کانفیگ
COPY --chown=appuser:appgroup src/ /app/src/
COPY --chown=appuser:appgroup config/ /app/config/
COPY --chown=appuser:appgroup models/ /app/models/
COPY --chown=appuser:appgroup gunicorn_conf.py /app/gunicorn_conf.py

# سوئیچ به کاربر امن
USER appuser

EXPOSE 8000

# سلامت‌سنجی بومی داکر
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

# اجرای سرویس با Gunicorn و ورکر Uvicorn
CMD ["gunicorn", "-c", "gunicorn_conf.py", "src.phase4_api:app"]
