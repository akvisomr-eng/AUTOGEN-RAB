# AutoGen RAB - image produksi (web). PORT dibaca dari env saat runtime.
FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY python/requirements.txt ./python/requirements.txt
RUN pip install -r python/requirements.txt
COPY . .

WORKDIR /app/python
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request,os; urllib.request.urlopen(f\"http://127.0.0.1:{os.environ.get('PORT','8080')}/api/health\", timeout=4)"

CMD ["python", "-m", "autogen.cli", "serve", "--host", "0.0.0.0"]
