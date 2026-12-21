# Stage 1: Verify tests before packaging
FROM python:3.12-alpine AS builder
WORKDIR /build
COPY app.py test_app.py ./
RUN python -m unittest discover -s . -p "test_*.py" -v

# Stage 2: Hardened non-root runtime image
FROM python:3.12-alpine AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

RUN apk update && \
    apk upgrade --no-cache && \
    addgroup -g 10001 -S appgroup && \
    adduser -u 10001 -S appuser -G appgroup

WORKDIR /app
COPY --from=builder /build/app.py ./app.py
RUN chown -R appuser:appgroup /app

USER 10001:10001
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz').read()" || exit 1

CMD ["python", "app.py"]
