# IntentFlow

IntentFlow is a multi-agent assistant built with **Python, FastAPI, LangGraph, Groq, and Langfuse**. A triage agent classifies each request, routes it to the right specialist, and records the complete execution path for inspection.

## Problem

A single general-purpose agent is difficult to control and debug. Different requests need different tools, and low-confidence requests should not receive confident automated answers.

IntentFlow separates those responsibilities:

```mermaid
flowchart TD
    User[User query] --> Triage[Triage agent]
    Triage -->|Factual question| Research[Research agent]
    Triage -->|Arithmetic| Calc[Calculation agent]
    Triage -->|Long text| Summary[Summarizer agent]
    Triage -->|Low confidence| Human[Human escalation]
    Research --> Aggregate[Response aggregator]
    Calc --> Aggregate
    Summary --> Aggregate
    Aggregate --> Response[Final response]
    Triage -. trace .-> Langfuse[Langfuse]
    Research -. trace .-> Langfuse
    Calc -. trace .-> Langfuse
    Summary -. trace .-> Langfuse
```

### Request execution sequence

This sequence shows how a request is routed to one specialist while Langfuse records the complete execution:

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant UI as IntentFlow UI
    participant API as FastAPI
    participant Graph as LangGraph
    participant Triage as Triage Agent
    participant Specialist as Specialist Agent
    participant Tool as Search or Calculator Tool
    participant Store as SQLite
    participant Langfuse

    User->>UI: Submit a query
    UI->>API: POST /api/query
    API->>Graph: Invoke graph with shared AgentState
    Graph->>Langfuse: Start request trace
    Graph->>Triage: Classify intent and confidence
    Triage->>Langfuse: Record routing decision

    alt Confidence below threshold
        Triage-->>Graph: Route to human escalation
        Graph->>Langfuse: Record escalation
    else Research request
        Triage-->>Graph: Route to research agent
        Graph->>Specialist: Execute research task
        Specialist->>Tool: Search the web
        Tool-->>Specialist: Relevant sources
        Specialist->>Langfuse: Record tool call and response
    else Calculation request
        Triage-->>Graph: Route to calculation agent
        Graph->>Specialist: Execute calculation task
        Specialist->>Tool: Safely evaluate expression
        Tool-->>Specialist: Numeric result
        Specialist->>Langfuse: Record tool call and response
    else Summarization request
        Triage-->>Graph: Route to summarizer agent
        Graph->>Specialist: Summarize supplied content
        Specialist->>Langfuse: Record model response
    end

    Graph->>Graph: Aggregate final response
    Graph-->>API: Return route, confidence, steps, and answer
    API->>Store: Save run history
    API->>Langfuse: Finish trace with output and latency
    API-->>UI: Return response
    UI-->>User: Display execution path and answer
```

## Key behavior

- A shared `AgentState` carries the query, route, confidence, tool output, answer, and node history.
- LangGraph conditional edges implement real specialist handoffs.
- Groq produces structured routing decisions and specialist responses.
- The research agent uses a bounded web-search tool.
- The calculation agent uses a safe AST evaluator—never Python `eval`.
- Low-confidence or sensitive requests terminate in human escalation.
- Langfuse receives graph/node/LLM traces, latency, tokens, sessions, and user metadata.
- SQLite stores a simple local run history.
- Deterministic fallback mode keeps the UI and tests usable without external keys.

## Run

```bash
cp .env.example .env
docker compose up --build
```

Open:

- Application: `http://localhost:8000`
- API docs: `http://localhost:8000/docs`
- Health: `http://localhost:8000/health`
- Langfuse dashboard: `http://localhost:3001`

The local Langfuse account is initialized automatically:

```text
Email:    admin@agent-observatory.local
Password: local-langfuse-password
```

Try these requests:

```text
Research what LangGraph is and explain it simply.
Calculate (245 * 18) / 7
Summarize: LangGraph models workflows as state, nodes, and edges.
Help
```

## Configure Groq

Create a Groq API key and add it to `.env`:

```env
GROQ_API_KEY=gsk_...
GROQ_MODEL=llama-3.1-8b-instant
```

Then recreate the API:

```bash
docker compose up -d --build --force-recreate api
```

Without a key, deterministic routing and responses are used.

## Langfuse observability

Langfuse v3 is self-hosted by the included Docker Compose stack. It includes the Langfuse web and worker services, PostgreSQL, ClickHouse, Redis, and MinIO. A local organization, project, API keys, and administrator are created automatically.

Each graph run uses the Langfuse LangChain callback and includes user, session, and `multi-agent` tags. After submitting a query, open `http://localhost:3001` and inspect the **Multi-Agent Traces** project.

The credentials and keys in Compose are intentionally local-development values. Replace every secret before deploying the stack.

## API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Check Groq and Langfuse configuration |
| `POST` | `/api/query` | Route and execute a query |
| `GET` | `/api/runs` | Read recent execution summaries |

Example:

```bash
curl -X POST http://localhost:8000/api/query \
  -H "content-type: application/json" \
  -d '{"query":"Calculate (245 * 18) / 7","user_id":"demo-user"}'
```

## Development

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
ruff check .
mypy agent_observatory
uvicorn agent_observatory.main:app --reload
```

## License

MIT © 2026 Riya Shah
