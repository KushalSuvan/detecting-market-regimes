FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends default-jre-headless curl \
    && rm -rf /var/lib/apt/lists/*
RUN useradd -u 1000 -m app
USER app
WORKDIR /app
COPY lakehouse/requirements.txt lakehouse/
RUN pip install --no-cache-dir --user -r lakehouse/requirements.txt
COPY lakehouse lakehouse
COPY tools tools
ENV PYTHON=python PYTHONUNBUFFERED=1 PUSHGATEWAY=pushgateway:9091
CMD ["sh", "-c", "while true; do tools/scripts/run_pipeline.sh; sleep 900; done"]
