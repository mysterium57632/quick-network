FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends iputils-ping \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY ping_dns.py dashboard.py dashboard_server.py container_start.py ./
RUN mkdir -p /data
EXPOSE 8000
CMD ["python", "container_start.py"]
