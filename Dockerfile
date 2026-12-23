FROM python:3.11-slim

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        tesseract-ocr \
        tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --shell /usr/sbin/nologin --uid 10001 kognit

RUN pip install --no-cache-dir uv

COPY pyproject.toml uv.lock ./

RUN uv sync --frozen --no-dev \
    && mkdir -p /app/uploads /home/kognit/.cache/huggingface \
    && chown -R kognit:kognit /app /home/kognit/.cache

COPY --chown=kognit:kognit app ./app
COPY --chown=kognit:kognit alembic.ini ./
COPY --chown=kognit:kognit alembic ./alembic

ENV HF_HOME=/home/kognit/.cache/huggingface \
    FASTEMBED_CACHE_PATH=/home/kognit/.cache/huggingface/fastembed

USER kognit

EXPOSE 8000

CMD ["uv", "run", "--no-sync", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
