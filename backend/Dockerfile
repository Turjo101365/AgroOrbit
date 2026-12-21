# syntax=docker/dockerfile:1
# AgroOrbit API (FastAPI). Uses requirements-render.txt (no PyTorch), like the Render deploy.
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8000 \
    DATABASE_URL=sqlite:////app/var/agroorbit.db \
    UPLOAD_DIR=/app/var/uploads
WORKDIR /app
COPY requirements-render.txt ./
RUN pip install -r requirements-render.txt
COPY . .
RUN useradd --create-home --uid 10001 app && mkdir -p /app/var/uploads && chown -R app:app /app/var
USER app
EXPOSE 8000
VOLUME ["/app/var"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ['PORT'], timeout=4)" || exit 1
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
