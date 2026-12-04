"""
Gunicorn configuration for CCPP Digital Twin Production API.
Optimized for multi-core industrial servers.
"""
import multiprocessing
import os

# اتصال به تمام اینترفیس‌ها روی پورت 8000
bind = f"0.0.0.0:{os.getenv('PORT', '8000')}"

# فرمول تجربی استاندارد برای تعداد Workerها در سیستم‌های I/O و CPU میکس
workers = int(os.getenv("WEB_CONCURRENCY", 1))
worker_class = "uvicorn_worker.UvicornWorker"


# تنظیمات تایم‌اوت و کیپ‌الایو
timeout = 120
keepalive = 5

# سطح لاگینگ
loglevel = os.getenv("LOG_LEVEL", "info")
accesslog = "-"
errorlog = "-"
