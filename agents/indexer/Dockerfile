FROM python:3.12-slim

WORKDIR /app

# Install git (needed for gitpython)
RUN apt-get update && apt-get install -y --no-install-recommends git wget && rm -rf /var/lib/apt/lists/*

# Install uv
RUN pip install uv --no-cache-dir

# Copy shared library and indexer
COPY shared/ ./shared/
COPY agents/indexer/ ./agents/indexer/

# Install shared then agent
RUN uv pip install --system ./shared/
RUN uv pip install --system ./agents/indexer/

# Create data directory
RUN mkdir -p /data

EXPOSE 8001

CMD ["python", "-m", "indexer.main"]
