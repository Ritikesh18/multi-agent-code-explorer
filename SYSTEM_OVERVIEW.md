# System Overview — FastAPI Codebase Chat

---

## The Problem

Large open-source codebases like FastAPI have thousands of lines of code spread across hundreds of files.

When a developer wants to answer questions like:
- *"How does dependency injection actually work?"*
- *"What classes inherit from APIRouter?"*
- *"How does FastAPI validate request bodies?"*

…they have to manually grep through files, read source code, and piece together the answer themselves. This is **slow, tedious, and requires deep prior knowledge** of the codebase structure.

---

## What This System Does

This system lets you **chat with the FastAPI codebase in plain English**.

You type a question → the system reads the actual source code → gives you an accurate, grounded answer.

It is not guessing or hallucinating. It:
1. Has cloned the real FastAPI GitHub repository
2. Parsed every Python file into a knowledge graph (Neo4j)
3. Uses specialized AI agents to look up real code and explain it

---

## How It Works — Step by Step

```
You type a question
        │
        ▼
   [Gateway :8080]
   Receives your message, adds a tracking ID (Correlation ID)
        │
        ▼
   [Orchestrator :8000]
   Uses Groq LLM to classify your question:
     - Is this a simple lookup? → call Graph Query only
     - Is this a deep analysis? → call Graph Query + Code Analyst
        │
        ├──────────────────────────────────┐
        ▼                                  ▼
[Graph Query :8002]               [Code Analyst :8003]
Runs Cypher queries on             Uses Groq LLM to read
Neo4j to find classes,             actual source code and
functions, relationships           explain what it does
        │                                  │
        └──────────────┬───────────────────┘
                       ▼
              [Orchestrator :8000]
              Combines both results,
              synthesizes a final answer
                       │
                       ▼
              [Gateway :8080]
              Returns answer to you
```

---

## The 5 Agents Explained Simply

All five agents are proper **MCP servers** — they speak the Model Context Protocol and expose callable tools over SSE (Server-Sent Events).

| Agent | Port | What It Does |
|-------|------|--------------|
| **Gateway** | 8080 | The front door. Accepts your HTTP/WebSocket requests. Passes them to the Orchestrator via plain HTTP. |
| **Orchestrator** | 8000 | The brain. An MCP server *and* an HTTP API on the same port. Exposes 4 MCP tools (`analyze_query`, `route_to_agents`, `get_conversation_context`, `synthesize_response`). Decides which agents to call, combines answers, remembers your conversation. |
| **Indexer** | 8001 | The librarian. Clones the FastAPI repo from GitHub, reads every `.py` file, extracts all classes/functions/imports/call-chains, stores them in Neo4j. Uses two-pass indexing: first writes all nodes, then wires up CALLS edges. |
| **Graph Query** | 8002 | The graph searcher. Runs Cypher queries on Neo4j to find relationships — "what inherits from X", "what does Y import", "what functions does Z call". |
| **Code Analyst** | 8003 | The code explainer. Takes actual source code snippets and uses Groq LLM to explain them in plain English. |

---

## What is a Session ID?

A **session_id** is a unique identifier that groups your messages into a **conversation**.

### Without session_id (stateless)
Each message is treated independently — the system has no memory of what you said before.

```json
POST /api/chat
{"message": "How does FastAPI work?"}
// System answers, but forgets this question immediately
```

### With session_id (multi-turn conversation)
The system remembers your previous messages and can answer follow-up questions.

```json
// Message 1
POST /api/chat
{"message": "What is the FastAPI class?", "session_id": "my-chat-1"}

// Message 2 — system knows you were just asking about FastAPI class
POST /api/chat
{"message": "What methods does it have?", "session_id": "my-chat-1"}

// Message 3 — system knows the context of the whole conversation
POST /api/chat
{"message": "How does it compare to Starlette?", "session_id": "my-chat-1"}
```

**Rules:**
- You can make up any session_id string: `"session1"`, `"alice"`, `"test-123"` — anything works
- If you omit it, a random UUID is generated and returned in the response (but since you don't know it, you can't continue that conversation)
- Sessions are stored in memory in the Orchestrator and expire after 1 hour of inactivity
- Each session stores up to 20 messages of history

---

## What Problem Does This Solve?

| Old Way | This System |
|---------|-------------|
| Manually grep/search source files | Ask in plain English |
| Read hundreds of lines to understand one feature | Get a concise, accurate explanation |
| No memory across questions | Conversation context across multiple questions |
| Requires deep codebase knowledge to find anything | Works for someone who has never seen the code |
| Static documentation goes out of date | Answers come from actual current source code |

---

## End-to-End Example

**You ask:** *"How does FastAPI's dependency injection work?"*

**What happens internally:**
1. Gateway receives your request, assigns `correlation_id: abc-123`
2. Orchestrator's `analyze_query` MCP tool classifies: intent = `code_analysis`, agents = `[graph_query, code_analyst]`, entities = `["Depends"]`
3. Orchestrator's `route_to_agents` MCP tool decides which tools to invoke on each agent
4. Graph Query searches Neo4j → finds `Depends` function, its file path, what it calls (`CALLS` edges), what calls it (`CALLS` in reverse)
5. Code Analyst reads the actual `Depends` source code → asks Groq LLM to explain it
6. Orchestrator's `synthesize_response` MCP tool combines both results into a final clear answer
7. You receive a structured explanation with code references

**Total time:** typically 3–8 seconds

---

## How to Test It (Swagger UI — No curl needed)

1. Open [http://localhost:8080/docs](http://localhost:8080/docs) in your browser
2. Click **POST /api/index** → Try it out → Execute (starts indexing FastAPI repo)
3. Watch status at **GET /api/index/status/{job_id}** until `"status": "completed"`
4. Click **POST /api/chat** → Try it out → paste a question → Execute
5. Use the same `session_id` in follow-up questions for a conversation

---

## Useful Endpoints

| URL | What It Shows |
|-----|---------------|
| [http://localhost:8080/docs](http://localhost:8080/docs) | Interactive API docs (Swagger UI) |
| [http://localhost:8080/health](http://localhost:8080/health) | Is the gateway running? |
| [http://localhost:8080/api/agents/health](http://localhost:8080/api/agents/health) | Are all 3 sub-agents healthy? |
| [http://localhost:8080/api/graph/statistics](http://localhost:8080/api/graph/statistics) | How many nodes/relationships in the graph? |
| [http://localhost:7474](http://localhost:7474) | Neo4j browser — explore the code graph visually |

---

## Sample Questions to Try

```
"What is the FastAPI class and what does it inherit from?"
"How does dependency injection work in FastAPI?"
"What classes inherit from APIRouter?"
"Explain how request validation works using Pydantic"
"What design patterns are used in the routing module?"
"How does FastAPI handle async vs sync route handlers?"
"What does the Depends function actually do under the hood?"
"Compare how Path and Query parameters are implemented"
```
