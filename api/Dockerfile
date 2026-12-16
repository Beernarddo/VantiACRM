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
# Só a API: as migrações rodam antes, no serviço "migrar" do docker-compose (python -m vantia.migrar),
# que é o único que recebe a senha do dono do banco.
# --no-proxy-headers: o uvicorn não reescreve o IP a partir de X-Forwarded-For; quem decide em que
#   proxy confiar é vantia/nucleo/acesso.py (ip_do_cliente).
# --ws-max-size: mensagem de WebSocket de no máximo 64 KB (o cliente só manda entrar/assinar/ping).
CMD ["uvicorn", "vantia.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers", "--ws-max-size", "65536"]
