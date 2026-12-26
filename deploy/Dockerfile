FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements-ml-lock.txt requirements-backend-lock.txt ./
RUN python -m pip install --no-cache-dir --only-binary=:all: \
    -r requirements-ml-lock.txt -r requirements-backend-lock.txt

COPY backend/__init__.py ./backend/
COPY backend/app ./backend/app
COPY ml ./ml
COPY data/*.py ./data/
COPY data/manifests ./data/manifests

USER 1000:1000
EXPOSE 8000

CMD ["python", "-m", "uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers", "--forwarded-allow-ips", "*"]
