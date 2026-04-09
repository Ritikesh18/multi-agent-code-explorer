FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends wget && rm -rf /var/lib/apt/lists/*

RUN pip install uv --no-cache-dir

COPY shared/ ./shared/
COPY agents/orchestrator/ ./agents/orchestrator/

RUN uv pip install --system ./shared/
RUN uv pip install --system ./agents/orchestrator/

EXPOSE 8000

CMD ["python", "-m", "orchestrator.main"]
