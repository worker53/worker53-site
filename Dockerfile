# worker53 — stdlib-only Python site
FROM python:3.12-slim-bookworm AS runtime

RUN groupadd --gid 1000 app \
    && useradd --uid 1000 --gid app --shell /bin/bash --create-home app

WORKDIR /app

COPY --chown=app:app . /app

RUN install -d -o app -g app /app/data \
    && chmod 755 /app/data

USER app

ENV PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8765

EXPOSE 8765

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8765/health').read()" || exit 1

CMD ["python", "-u", "server.py"]