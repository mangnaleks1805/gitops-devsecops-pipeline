# Stage 1: Verify tests before packaging
FROM python:3.12-alpine AS builder
WORKDIR /build
COPY app.py test_app.py ./
RUN python -m unittest discover -s . -p "test_*.py" -v

# Stage 2: Hardened non-root runtime image
FROM python:3.12-alpine AS runtime
ARG APP_VERSION=1.0.0
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    APP_VERSION=${APP_VERSION}

RUN apk update && \
    apk upgrade --no-cache && \
    addgroup -g 10001 -S appgroup && \
    adduser -u 10001 -S appuser -G appgroup

WORKDIR /app
COPY --from=builder /build/app.py ./app.py
RUN chown -R appuser:appgroup /app

USER 10001:10001
EXPOSE 8080

CMD ["python", "app.py"]
