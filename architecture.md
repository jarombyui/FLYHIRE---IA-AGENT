# Architecture — FlyHire Connect AI Business Operations Agent

Human-centric rule: the model **proposes**, a person **disposes**. Sensitive CRM and ads writes never run without an explicit approval.

## System diagram

```mermaid
flowchart TB
    subgraph Frontend["Frontend"]
        UI["Streamlit UI<br/>chat · charts · approve/reject"]
    end

    subgraph Backend["Backend"]
        API["FastAPI"]
        Agent["LangGraph agent"]
        Tools["Tools: Analysis · CRM · Ads · Notifications"]
    end

    subgraph AI["AI"]
        LLM["GPT-4o / DeepSeek / Claude"]
        Emb["OpenAI embeddings<br/>text-embedding-3-small"]
    end

    subgraph Database["Database"]
        PG[("PostgreSQL")]
        CRM[("Leads · Companies · Interactions")]
        KB[("Knowledge documents + JSONB embeddings")]
        Audit[("Action logs")]
    end

    UI -->|HTTP| API
    API --> Agent
    Agent --> LLM
    Agent --> Emb
    Agent --> Tools
    Tools --> PG
    Emb --> KB
    PG --- CRM
    PG --- KB
    PG --- Audit
```

This matches the assessment diagram: Streamlit talks to FastAPI; FastAPI hosts the LangGraph agent; the agent uses an LLM plus tools; tools read and write PostgreSQL (relational CRM data). Knowledge embeddings are stored as JSONB and ranked with cosine similarity in Python so the prototype runs on a stock local Postgres. Docker Compose can start a `pgvector` image if you prefer that path.

## Agent graph

```mermaid
flowchart TD
    START([START]) --> C[classifier]
    C --> A[analyzer]
    A --> R[rag_retriever]
    R --> D[diagnostician]
    D --> REC[recommender]
    REC --> PAUSE{{interrupt: wait for human}}
    PAUSE -->|approve| H[human_approval]
    PAUSE -->|reject| END1([END — nothing executed])
    H -->|approved| X[executor]
    H -->|rejected| END1
    X --> END2([END — audit log written])
```

LangGraph is compiled with `interrupt_before=["human_approval"]` and a `MemorySaver` checkpointer. `/api/chat` runs until the interrupt. `/api/approve` updates state (`approved`, `selected_action`) and resumes the graph.

## Data model

- `companies` — SolarTech Solutions, $8,000 ads budget
- `leads` — 350 rows: source mix and status mix from the assessment
- `interactions` — follow-up history; new `task` rows appear after an approved call list
- `ads_campaigns` — Google $5,000 / Meta $3,000
- `knowledge_documents` — playbooks with 1536-d embeddings stored as JSONB
- `action_logs` — proposed / executed / rejected (the trust record)

## Design decisions

| Decision | Why |
|---|---|
| Dedicated analyzer node, not only free-form tool calling | The SolarTech demo must always compute the same funnel math |
| RAG over a small playbook corpus | Separates general sales knowledge from tenant CRM facts |
| HITL interrupt in the graph, not a UI-only confirm | Approval is part of the control plane; a UI bug cannot silently write |
| Simulated ads/email connectors | Honest prototype: no fake “live Meta API” |
| DBeaver scripts and views | Evaluators can verify 350 leads and post-approval writes without reading Python |
| Deterministic LLM fallback | The prototype still diagnoses if API keys are missing |

## Production changes (assessment final question)

If this served hundreds of businesses:

1. **Multi-tenant isolation** — tenant_id on every row, row-level security, per-tenant vector indexes, no shared MemorySaver.
2. **Durable graph state** — Postgres/Redis checkpointer, not in-process memory.
3. **Connectors** — real CRM and ads adapters behind the same tool interface, with secrets in a vault and scoped OAuth.
4. **Eval + observability** — golden traces for diagnosis quality, LangSmith/OpenTelemetry, cost and latency budgets per tenant.
5. **Policy engine** — who can approve budget moves vs. call-list writes; four-eyes for high-risk actions.
6. **Async workers** — bulk CRM writes and embeddings on a queue, not inside the API request.
7. **Human review UI** — a queue of pending actions, not only a chat thread.
