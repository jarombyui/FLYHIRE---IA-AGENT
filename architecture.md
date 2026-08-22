# Architecture — FlyHire Connect AI Business Operations Agent

Human-centric rule: the model **proposes**, a person **disposes**. Sensitive CRM and ads writes never run without an explicit approval.

## System diagram

```mermaid
flowchart TB
    subgraph Frontend["Frontend"]
        UI["Streamlit 8-step console<br/>use the system + see the graph"]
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

Streamlit talks to FastAPI. FastAPI hosts the LangGraph agent. The agent uses a chat model plus tools. Tools read and write PostgreSQL. Knowledge embeddings are stored as JSONB and ranked with cosine similarity in Python so the prototype runs on stock local Postgres.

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

LangGraph is compiled with `interrupt_before=["human_approval"]` and a `MemorySaver` checkpointer.

- `POST /api/chat` runs until the interrupt and returns diagnosis + recommendations.
- `POST /api/approve` updates state (`approved`, `selected_action`, `decided_by`) and resumes the graph.
- Conversation memory for that decision cycle is the checkpointer keyed by `thread_id`, plus the UI session transcript.

## Guided UI mapped to the graph

| UI step | Operator action | Internal node |
|---|---|---|
| 1. Ready the workspace | Name the operator, confirm API/DB | health / session |
| 2. Submit the request | Run the SolarTech scenario | START → `/api/chat` |
| 3. Classify | Read intent | `classifier` |
| 4. Analyze CRM and ads | Inspect KPIs and charts | `analyzer` |
| 5. Retrieve playbooks | Open ranked documents | `rag_retriever` |
| 6. Diagnose | Read root cause + evidence | `diagnostician` |
| 7. Approve one action | Review, then type EXECUTE | `recommender` → interrupt → `human_approval` → `executor` |
| 8. Verify the audit | Check payload + DBeaver | `action_logs` / `interactions` |

Steps 3–7 stay locked until a diagnosis exists. Step 8 stays locked until a human decision.

## Data and knowledge model

- `companies` — SolarTech Solutions, $8,000 ads budget, `ops_settings` for the published SLA
- `leads` — 350 rows: source mix and status mix from the assessment
- `interactions` — follow-up, nurture, and recycle rows after an approved action
- `ads_campaigns` — Google $5,000 / Meta $3,000
- `knowledge_documents` — playbooks with 1536-d embeddings stored as JSONB
- `action_logs` — proposed / executed / rejected (the trust record)

Playbooks live in `data/knowledge_docs.json` (speed-to-lead SLA, appointment-rate diagnosis, Google vs Meta, referrals as a quality benchmark, HITL rules). They are **not** tenant CRM facts. Tenant facts always come from SQL tools.

## Design decisions

| Decision | Why |
|---|---|
| Dedicated analyzer node, not only free-form tool calling | The SolarTech demo must always compute the same funnel math |
| RAG over a small playbook corpus | Separates general sales knowledge from tenant CRM facts |
| HITL interrupt in the graph, not a UI-only confirm | Approval is part of the control plane; a UI bug cannot silently write |
| Closed six-action catalog + typed EXECUTE | Dropdowns and checkboxes cannot write; the API rejects token-less approvals |
| Simulated ads/email connectors | Honest prototype: no fake “live Meta API” |
| DBeaver scripts and views | Evaluators can verify 350 leads and post-approval writes without reading Python |
| Deterministic LLM fallback | The prototype still diagnoses if API keys are missing |
| 8-step guided console | Anyone can operate the system and see the internal graph |

## Production changes (assessment final question)

If this became a production AI Business Operations platform serving **hundreds of businesses**, the prototype architecture would change in these ways:

1. **Multi-tenant isolation** — `tenant_id` on every row, PostgreSQL row-level security, per-tenant vector indexes, and no shared in-process `MemorySaver`. One company’s leads must never appear in another company’s diagnosis.
2. **Durable graph state** — Postgres or Redis checkpointer. Today a uvicorn reload drops pending approvals (`thread_id` 404). Production cannot lose a mid-flight HITL decision.
3. **Real connectors** — keep the same tool interface (`analyze_lead_data`, `reallocate_budget`, `create_follow_up_tasks`) but swap the simulated adapters for HubSpot/Salesforce and Google/Meta APIs. Secrets belong in a vault with scoped OAuth, not a local `.env`.
4. **Eval + observability** — golden traces for “follow-up vs cut-ads” quality, LangSmith or OpenTelemetry, and per-tenant cost and latency budgets so one tenant cannot exhaust the model quota.
5. **Policy engine** — who can approve a call list vs a budget move; four-eyes for high-risk spend changes; SoD-style roles like an ERP change-control board.
6. **Async workers** — bulk CRM writes and embedding jobs on a queue. A 40-lead task list is fine in-request; a 40,000-lead backlog is not.
7. **Human review queue** — a worklist of pending actions across tenants, not only a single Streamlit thread. The 8-step console becomes the pattern for that queue, not the only surface.

The product rule does not change: the model proposes, a named human disposes, and every write has an audit row.
