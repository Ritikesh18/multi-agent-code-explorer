# FastAPI Codebase Chat — Multi-Agent MCP System

A production-grade multi-agent system that answers questions about the [FastAPI](https://github.com/tiangolo/fastapi) open-source codebase. Users ask plain-English questions; specialized MCP agents collaborate to deliver accurate answers backed by a Neo4j knowledge graph.

---

## Architecture

```
User
  │ HTTP / WebSocket
  ▼
┌──────────────────────────────┐
│     Gateway  :8080           │  FastAPI app — external-facing REST + WebSocket
└──────────────┬───────────────┘
               │ HTTP POST /orchestrate
               ▼
┌──────────────────────────────┐
│   Orchestrator  :8000        │  Routes queries, manages memory, synthesizes answers
└──────┬──────────────┬────────┘
       │ MCP/SSE      │ MCP/SSE
       ▼              ▼
┌────────────┐  ┌──────────────┐  ┌─────────────────┐
│  Indexer   │  │ Graph Query  │  │  Code Analyst   │
│  :8001     │  │  :8002       │  │  :8003          │
└─────┬──────┘  └──────┬───────┘  └────────┬────────┘
      │                │                   │
      └────────────────┼───────────────────┘
                       ▼
              ┌────────────────┐
              │  Neo4j  :7687  │  Knowledge graph of FastAPI codebase
              └────────────────┘
```

### Agent Responsibilities

| Agent | Port | Role |
|-------|------|------|
| **Gateway** | 8080 | External REST + WebSocket API. Injects correlation IDs. |
| **Orchestrator** | 8000 | **MCP server** + HTTP API. Exposes `analyze_query`, `route_to_agents`, `get_conversation_context`, `synthesize_response` as MCP tools. Routes queries, manages session memory, synthesizes answers. |
| **Indexer** | 8001 | MCP server. Clones FastAPI repo; parses Python ASTs; populates Neo4j graph (two-pass: nodes then CALLS edges). |
| **Graph Query** | 8002 | MCP server. Cypher queries: entity lookup, relationship traversal, dependency tracing, CALLS chain analysis. |
| **Code Analyst** | 8003 | MCP server. LLM-powered code understanding: analysis, pattern detection, explanations. |

---

## Quick Start

### Prerequisites
- [Docker](https://docs.docker.com/get-docker/) + Docker Compose
- A [Groq API key](https://console.groq.com/) (free tier available)

### 1. Clone and configure

```bash
git clone <your-repo-url>
cd fastapi-codebase-chat

cp .env.example .env
# Edit .env and set your GROQ_API_KEY
```

### 2. Start all services

```bash
docker-compose up --build
```

This starts: Neo4j, Indexer, Graph Query, Code Analyst, Orchestrator, Gateway.

Wait ~30 seconds for all health checks to pass.

### 3. Index the FastAPI repository

```bash
curl -X POST http://localhost:8080/api/index \
  -H "Content-Type: application/json" \
  -d '{"repo_url": "https://github.com/tiangolo/fastapi"}'
```

Returns a `job_id`. Poll for completion:

```bash
curl http://localhost:8080/api/index/status/<job_id>
```

Indexing typically takes 2–5 minutes.

### 4. Chat with the codebase

```bash
curl -X POST http://localhost:8080/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What is the FastAPI class and what does it do?"}'
```

Or start a multi-turn conversation with a session:

```bash
curl -X POST http://localhost:8080/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "How does dependency injection work?", "session_id": "my-session"}'
```

---

## API Reference

### `POST /api/chat`
Send a message to the multi-agent system.

**Request:**
```json
{
  "message": "How does FastAPI handle request validation?",
  "session_id": "optional-session-id"
}
```

**Response:**
```json
{
  "session_id": "uuid",
  "message": "FastAPI uses Pydantic models for request validation...",
  "agent_trace": ["graph_query", "code_analyst"],
  "correlation_id": "uuid"
}
```

### `WebSocket /ws/chat`
Real-time chat. Send JSON `{"message": "...", "session_id": "..."}`.

### `POST /api/index`
Trigger repository indexing.

**Request:**
```json
{"repo_url": "https://github.com/tiangolo/fastapi", "incremental": false}
```

### `GET /api/index/status/{job_id}`
Check indexing progress.

### `GET /api/agents/health`
Health status of all agents.

### `GET /api/graph/statistics`
Node and relationship counts from the knowledge graph.

---

## Sample Queries

**Simple (single agent):**
- `"What is the FastAPI class?"`
- `"Show me the docstring for the Depends function"`

**Medium (2-3 agents):**
- `"How does FastAPI handle request validation?"`
- `"What classes inherit from APIRouter?"`
- `"Find all decorators used in the routing module"`

**Complex (multi-agent synthesis):**
- `"Explain the complete lifecycle of a FastAPI request"`
- `"How does dependency injection work and show me examples from the codebase"`
- `"Compare how Path and Query parameters are implemented"`
- `"What design patterns are used in FastAPI's core and why?"`

---

## Neo4j Knowledge Graph Schema

### Nodes
| Label | Key Properties |
|-------|----------------|
| `Module` | `file_path`, `name`, `docstring` |
| `Class` | `name`, `file_path`, `line_number`, `docstring`, `decorators` |
| `Function` | `name`, `file_path`, `line_number`, `is_async`, `signature` |
| `Method` | `name`, `file_path`, `class_name`, `is_async` |
| `Parameter` | `name`, `type_hint` |
| `Decorator` | `name` |
| `Import` | `module` |

### Relationships
| Relationship | From → To |
|-------------|-----------|
| `CONTAINS` | Module → Class/Function; Class → Method |
| `IMPORTS` | Module → Import |
| `INHERITS_FROM` | Class → Class |
| `DECORATED_BY` | Class/Function → Decorator |
| `HAS_PARAMETER` | Function/Method → Parameter |
| `CALLS` | Function/Method → Function/Method |

Access the Neo4j Browser at `http://localhost:7474` (user: `neo4j`, password: `password`).

---

## Project Structure

```
fastapi-codebase-chat/
├── shared/                    # Shared Pydantic models, logging, Neo4j client
├── agents/
│   ├── indexer/               # MCP server: repo clone + AST parsing
│   ├── graph_query/           # MCP server: Cypher queries
│   ├── code_analyst/          # MCP server: LLM code analysis
│   └── orchestrator/          # MCP server + HTTP: routing + synthesis
├── gateway/                   # FastAPI gateway: REST + WebSocket
├── docker-compose.yml
├── .env.example
└── README.md
```

Each agent is an independent Python package with its own `pyproject.toml`, `Dockerfile`, and `tests/`.

---

## Development

### Running tests

```bash
# Per agent (example: indexer)
cd agents/indexer
pip install -e ".[dev]" -e "../../shared"
pytest --cov=indexer --cov-report=term-missing

# Gateway
cd gateway
pip install -e ".[dev]" -e "../shared"
pytest --cov=gateway --cov-report=term-missing
```

### Running an agent locally

```bash
cd agents/indexer
pip install -e . -e ../../shared
python -m indexer.main
```

---

## Configuration

All configuration is via environment variables. See [.env.example](.env.example).

| Variable | Description | Default |
|----------|-------------|---------|
| `GROQ_API_KEY` | Groq API key (**required**) | — |
| `NEO4J_URI` | Neo4j bolt URI | `bolt://neo4j:7687` |
| `NEO4J_USER` | Neo4j username | `neo4j` |
| `NEO4J_PASSWORD` | Neo4j password | `password` |
| `FASTAPI_REPO_URL` | Repository to index | `https://github.com/tiangolo/fastapi` |
| `REPO_CLONE_PATH` | Local clone path | `/data/fastapi-repo` |
| `LOG_LEVEL` | Logging level | `INFO` |
| `ENVIRONMENT` | Runtime environment | `development` |

---

## Design Decisions

### Why MCP (Model Context Protocol)?
MCP provides a standardised protocol for agent tool communication with built-in SSE transport, tool schemas, and session management. All five agents are proper MCP servers — including the Orchestrator, which exposes `analyze_query`, `route_to_agents`, `get_conversation_context`, and `synthesize_response` as callable MCP tools while simultaneously serving the Gateway via a plain HTTP API on the same port.

### Why Neo4j?
A graph database naturally represents code relationships (inheritance, imports, calls). Cypher queries for "what inherits from X" or "what does Y depend on" are trivial in a graph but complex in SQL or a vector store.

### Why Groq?
Groq provides extremely fast LLM inference (typically 300+ tokens/sec) which is critical for multi-hop agent calls. The `llama-3.3-70b-versatile` model is state-of-the-art for code reasoning tasks.

### Conversation Memory
Session memory is stored in-process in the Orchestrator with TTL-based cleanup. For production, this would be backed by Redis for persistence and horizontal scaling.

### Orchestration Strategy
The Orchestrator uses LLM-based query classification to decide which agents to call and in what order. For simple lookups it calls only Graph Query. For complex questions it fans out to both Graph Query and Code Analyst, then synthesizes.

---

## Known Limitations & Future Improvements

- **In-memory session store**: Replace with Redis for production multi-replica deployments
- **Indexing granularity**: Currently indexes module-level entities; cross-file call graph analysis could be added
- **Incremental indexing**: The `incremental=True` flag is accepted but full re-indexing is performed (improvement: git-diff-based updates)
- **CALLS indexing is two-pass**: All nodes are written first, then CALLS relationships are resolved in a second pass to ensure callees exist
- **Streaming responses**: WebSocket endpoint streams complete responses; chunk streaming could be added
- **Authentication**: No auth on any endpoint; add API key middleware for production

---

## Walkthrough

See [WALKTHROUGH.md](WALKTHROUGH.md) for a 15-minute written walkthrough demonstrating:
1. System startup and health verification
2. Repository indexing process
3. Example queries showing multi-agent collaboration
4. Neo4j graph exploration
5. Observability features (correlation IDs, structured logs)
