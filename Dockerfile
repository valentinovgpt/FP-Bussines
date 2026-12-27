FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DATA_DIR=/app/data \
    API_HOST=0.0.0.0

WORKDIR /app

COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY ops ./ops
COPY data ./data
COPY index.html app.js styles.css ./
COPY .env.example ./

RUN useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app
USER appuser

VOLUME ["/app/data"]

# This is a local readiness check, not a claim that external FunPay/Telegram
# credentials are valid. Connectivity is verified only by staging smoke tests.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-m", "ops.readiness"]

ENTRYPOINT ["python", "-m", "app"]
