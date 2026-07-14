FROM python:3.12-slim
WORKDIR /srv/parlure
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
 && pip install --no-cache-dir "psycopg[binary]>=3.1"   # Postgres driver for prod
COPY . .
ENV PYTHONUNBUFFERED=1
EXPOSE 8000
# Seed is idempotent — safe on every boot.
CMD ["sh", "-c", "python -m app.seed && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
