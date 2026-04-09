FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends wget && rm -rf /var/lib/apt/lists/*

RUN pip install uv --no-cache-dir

COPY shared/ ./shared/
COPY agents/code_analyst/ ./agents/code_analyst/

RUN uv pip install --system ./shared/
RUN uv pip install --system ./agents/code_analyst/

RUN mkdir -p /data

EXPOSE 8003

CMD ["python", "-m", "code_analyst.main"]
