"""Gunicorn production config."""
import os

bind = f"0.0.0.0:{os.getenv('PORT', '5055')}"
workers = int(os.getenv("WEB_CONCURRENCY", "3"))
threads = int(os.getenv("WEB_THREADS", "2"))
timeout = int(os.getenv("WEB_TIMEOUT", "60"))
accesslog = "-"       # stdout
errorlog = "-"        # stderr
loglevel = os.getenv("LOG_LEVEL", "info")
