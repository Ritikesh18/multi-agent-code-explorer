FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends wget && rm -rf /var/lib/apt/lists/*

RUN pip install uv --no-cache-dir

COPY shared/ ./shared/
COPY agents/graph_query/ ./agents/graph_query/

RUN uv pip install --system ./shared/
RUN uv pip install --system ./agents/graph_query/

EXPOSE 8002

CMD ["python", "-m", "graph_query.main"]
