# syntax=docker/dockerfile:1

FROM python:3.12-slim AS builder
WORKDIR /build

COPY pyproject.toml README.md ./
COPY bible_analysis/ ./bible_analysis/
COPY deploy/ ./deploy/

RUN mkdir -p /out && \
    if [ -s /build/deploy/seed/bible_analysis.db.gz ]; then \
      gunzip -c /build/deploy/seed/bible_analysis.db.gz > /out/bible_analysis.db; \
    else \
      python3 -m bible_analysis --data-dir /tmp/data --db /out/bible_analysis.db ingest --tier full && \
      python3 -m bible_analysis --data-dir /tmp/data --db /out/bible_analysis.db build-traditions && \
      python3 -m bible_analysis --data-dir /tmp/data --db /out/bible_analysis.db build-morphology --offline && \
      python3 -m bible_analysis --db /out/bible_analysis.db build-embeddings --backend svd && \
      python3 -m bible_analysis --data-dir /tmp/data --db /out/bible_analysis.db build-context --offline --backend svd && \
      rm -rf /tmp/data; \
    fi && \
    python3 -m bible_analysis --db /out/bible_analysis.db validate && \
    chmod 0444 /out/bible_analysis.db && \
    touch -d @1700000000 /out/bible_analysis.db

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    BIBLE_DB_PATH=/data/bible_analysis.db \
    BIBLE_DB_IMMUTABLE=1

RUN useradd --system --uid 10001 --create-home appuser && mkdir -p /app /data && chown appuser:appuser /app /data
WORKDIR /app

COPY --from=builder /out/bible_analysis.db /data/bible_analysis.db
COPY --chown=appuser:appuser bible_analysis/ ./bible_analysis/

USER appuser
EXPOSE 8080
CMD ["python3", "-m", "bible_analysis", "serve", "--host", "0.0.0.0"]
