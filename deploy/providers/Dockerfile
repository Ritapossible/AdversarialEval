# The provider-kit Miners in one small image. Standard library only: no pip install.
#   docker build -f deploy/providers/Dockerfile -t ae-providers .
#   docker run -d --restart unless-stopped -p 127.0.0.1:8080:8080 ae-providers
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/* && useradd --system --uid 10001 miner
WORKDIR /app
COPY providers/ providers/
USER miner
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8080/healthz',timeout=4)"
CMD ["python", "-m", "providers.serve", "--host", "0.0.0.0", "--port", "8080"]
