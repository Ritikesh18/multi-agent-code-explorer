# System Walkthrough

## 1. Architecture Overview

The system consists of 6 services communicating over Docker networking:

```
Gateway (8080) ──HTTP──▶ Orchestrator (8000) ──MCP/SSE──▶ Indexer    (8001)
                          (MCP server + HTTP)  ──MCP/SSE──▶ Graph Query (8002) ──▶ Neo4j (7687)
                                               ──MCP/SSE──▶ Code Analyst (8003)
```

All five agents are proper **MCP servers** — they expose tools over SSE transport.

| Agent | Type | Key Responsibility |
|-------|------|--------------------|
| **Gateway** | FastAPI HTTP | Accepts user requests, injects correlation IDs, proxies to Orchestrator |
| **Orchestrator** | MCP server + HTTP API | Exposes `analyze_query`, `route_to_agents`, `get_conversation_context`, `synthesize_response` as MCP tools; also serves the Gateway via plain HTTP on `/orchestrate` |
| **Indexer** | MCP server | Clones FastAPI repo, parses ASTs, writes nodes then CALLS relationships (two-pass) |
| **Graph Query** | MCP server | Cypher queries for entity lookup, inheritance, imports, CALLS chain traversal |
| **Code Analyst** | MCP server | Groq LLM code explanation and pattern analysis |

## 2. Setup

```bash
cp .env.example .env
# Set GROQ_API_KEY in .env

docker-compose up --build
# Wait for all services to pass health checks (~30-60s)
```

Verify all agents are healthy:
```bash
curl http://localhost:8080/api/agents/health
```

Expected response:
```json
{
  "overall": "healthy",
  "agents": [
    {"name": "indexer", "status": "healthy"},
    {"name": "graph_query", "status": "healthy"},
    {"name": "code_analyst", "status": "healthy"}
  ]
}
```

## 3. Indexing the FastAPI Repository

Trigger indexing:
```bash
curl -X POST http://localhost:8080/api/index \
  -H "Content-Type: application/json" \
  -d '{"repo_url": "https://github.com/tiangolo/fastapi"}'
```

Response:
```json
{"job_id": "abc-123", "status": "running", "created_at": "..."}
```

Poll for completion:
```bash
curl http://localhost:8080/api/index/status/abc-123
```

When complete:
```json
{
  "job_id": "abc-123",
  "status": "completed",
  "stats": {
    "files_total": 127,
    "files_parsed": 124,
    "files_failed": 3,
    "entities": 892,
    "calls_relationships": 4231
  }
}
```

> **Two-pass indexing:** The Indexer first writes all nodes (modules, classes, functions, methods) in pass 1, then resolves `CALLS` relationships in pass 2. This ensures every callee node exists before the edge is created.

View graph statistics:
```bash
curl http://localhost:8080/api/graph/statistics
```

Alternatively, browse the Neo4j graph at http://localhost:7474 (neo4j/password).

Example Cypher to explore:
```cypher
// All classes
MATCH (c:Class) RETURN c.name, c.file_path LIMIT 10

// Inheritance hierarchy
MATCH (c:Class)-[:INHERITS_FROM]->(p:Class) RETURN c.name, p.name LIMIT 20

// Decorated functions
MATCH (f:Function)-[:DECORATED_BY]->(d:Decorator) RETURN f.name, d.name LIMIT 20

// CALLS chain — what does a function call?
MATCH (f:Function {name: "get_openapi"})-[:CALLS*1..3]->(callee)
RETURN f.name, callee.name LIMIT 30

// What calls a given function?
MATCH (caller)-[:CALLS]->(f:Function {name: "Depends"})
RETURN caller.name, labels(caller) LIMIT 20
```

## 4. Example Queries

### Simple Lookup
```bash
curl -X POST http://localhost:8080/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What is the FastAPI class?"}'
```

**Agent trace**: `graph_query` only
**How it works**: Orchestrator classifies as `simple_lookup`, calls `find_entity("FastAPI")` on Graph Query, synthesizes with Groq.

---

### Relationship Query
```bash
curl -X POST http://localhost:8080/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What classes inherit from APIRouter?", "session_id": "demo-1"}'
```

**Agent trace**: `graph_query`
**How it works**: `get_subclasses("APIRouter")` Cypher traversal returns all subclasses.

---

### Code Analysis
```bash
curl -X POST http://localhost:8080/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Explain how the Depends function works", "session_id": "demo-1"}'
```

**Agent trace**: `graph_query`, `code_analyst`
**How it works**: Graph Query finds `Depends` entity and its file_path; Code Analyst reads the source and calls Groq to explain the implementation.

---

### Complex Multi-Agent Synthesis
```bash
curl -X POST http://localhost:8080/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "How does dependency injection work and what design patterns does it use?", "session_id": "demo-1"}'
```

**Agent trace**: `graph_query`, `code_analyst`
**How it works**:
1. Orchestrator classifies as `complex_synthesis`
2. Graph Query: find `Depends`, get dependencies, trace imports
3. Code Analyst: read source, detect patterns (e.g. Strategy pattern in dependency resolution)
4. Orchestrator synthesizes both results into coherent answer

---

### Multi-Turn Conversation
```bash
# First message
curl -X POST http://localhost:8080/api/chat \
  -d '{"message": "What are the main classes in FastAPI?", "session_id": "my-session"}'

# Follow-up (uses conversation history)
curl -X POST http://localhost:8080/api/chat \
  -d '{"message": "Which of those classes handle routing?", "session_id": "my-session"}'

# Further follow-up
curl -X POST http://localhost:8080/api/chat \
  -d '{"message": "Show me the implementation of the most important one", "session_id": "my-session"}'
```

## 5. WebSocket Demo

```javascript
const ws = new WebSocket('ws://localhost:8080/ws/chat');

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log('Answer:', data.message);
  console.log('Agents used:', data.agent_trace);
};

ws.send(JSON.stringify({
  message: "What is FastAPI?",
  session_id: "ws-session-1"
}));
```

## 6. Observability

Every request gets a `X-Correlation-ID` header. All logs are JSON-structured and include this ID:

```bash
# View orchestrator logs
docker-compose logs orchestrator | head -50

# Example log line:
# {"event": "query_classified", "intent": "code_analysis", "agents": ["graph_query", "code_analyst"],
#  "correlation_id": "abc-123", "service": "orchestrator", "level": "info", "timestamp": "..."}
```

## 7. MCP Protocol

All five agents are MCP servers exposing tools over SSE. The Orchestrator is unique: it is both an MCP server (callable via `/sse`) **and** an HTTP server (callable via `/orchestrate`).

**SSE endpoints:**
| Agent | SSE URL |
|-------|---------|
| Orchestrator | `http://orchestrator:8000/sse` |
| Indexer | `http://indexer:8001/sse` |
| Graph Query | `http://graph_query:8002/sse` |
| Code Analyst | `http://code_analyst:8003/sse` |

**Orchestrator MCP tools** (callable by any MCP client):
| Tool | What it does |
|------|--------------|
| `analyze_query` | Classifies query intent and extracts key entities |
| `route_to_agents` | Decides which agents and tools should handle the query |
| `get_conversation_context` | Returns the full conversation history for a session |
| `synthesize_response` | Combines agent results into a coherent final answer |

**Sub-agent MCP tools** (called by the Orchestrator):
- Indexer: `index_repository`, `index_single_file`, `parse_python_source`, `extract_file_entities`, `get_index_status`
- Graph Query: `find_entity`, `get_dependencies`, `get_dependents`, `trace_imports`, `find_related`, `execute_query`, `get_subclasses`, `find_by_decorator`, `get_graph_statistics`
- Code Analyst: `analyze_function`, `analyze_class`, `find_patterns`, `get_code_snippet`, `explain_implementation`, `compare_implementations`
