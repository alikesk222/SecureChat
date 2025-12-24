# SecureChat Server Dockerfile
# Multi-stage build for optimized image size

# ═══════════════════════════════════════════════════════════════════════════════
# Stage 1: Builder
# ═══════════════════════════════════════════════════════════════════════════════
FROM python:3.11-slim as builder

WORKDIR /app

# Sistem bağımlılıkları
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# Python bağımlılıkları
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# ═══════════════════════════════════════════════════════════════════════════════
# Stage 2: Runtime
# ═══════════════════════════════════════════════════════════════════════════════
FROM python:3.11-slim as runtime

# Güvenlik: non-root kullanıcı
RUN groupadd -r securechat && useradd -r -g securechat securechat

WORKDIR /app

# Builder'dan Python paketlerini kopyala
COPY --from=builder /root/.local /home/securechat/.local
ENV PATH=/home/securechat/.local/bin:$PATH

# Uygulama dosyalarını kopyala
COPY --chown=securechat:securechat . .

# Logs ve certs dizinleri
RUN mkdir -p /app/logs /app/certs && \
    chown -R securechat:securechat /app/logs /app/certs

# Kullanıcıyı değiştir
USER securechat

# Port
EXPOSE 8765

# Sağlık kontrolü
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import socket; s=socket.socket(); s.settimeout(5); s.connect(('127.0.0.1', 8765)); s.close()" || exit 1

# Ortam değişkenleri
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    CHAT_HOST=0.0.0.0 \
    CHAT_PORT=8765

# Başlatma komutu
CMD ["python", "main.py", "--mode", "server"]
