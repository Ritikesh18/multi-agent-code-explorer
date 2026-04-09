FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends wget && rm -rf /var/lib/apt/lists/*

RUN pip install uv --no-cache-dir

COPY shared/ ./shared/
COPY gateway/ ./gateway/

RUN uv pip install --system ./shared/
RUN uv pip install --system ./gateway/

EXPOSE 8080

CMD ["python", "-m", "gateway.main"]
