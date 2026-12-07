FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TZ=America/Sao_Paulo
RUN apt-get update && apt-get install -y --no-install-recommends tzdata curl && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 vantia
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
USER vantia
EXPOSE 8000
# A API aplica as migrações pendentes antes de subir (python -m vantia.migrar).
CMD ["sh", "-c", "python -m vantia.migrar && exec uvicorn vantia.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]
