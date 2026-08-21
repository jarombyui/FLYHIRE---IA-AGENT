# FlyHire Connect — AI Business Operations Agent

Human-centric operations agent for the FlyHire Connect AI Engineer assessment.

The model classifies a business request, retrieves playbooks (RAG), analyzes CRM and ads data, diagnoses a likely cause, and proposes actions. **A person must approve every sensitive write.** The AI does not run the company.

> AI analyzes. Humans decide. Trust is the product.

## The scenario

SolarTech Solutions spends **$8,000 / month** on ads, has **350 CRM leads**, and a **low appointment rate**. Sales is not keeping up with follow-up.

The seeded data is built so that diagnosis is visible in SQL, not only in model prose:

- 180 leads sit in `New`
- those New leads have **no** `last_contacted_at`
- Google Ads $5,000 / 150 leads and Facebook Ads $3,000 / 100 leads still flow into that backlog
- Referrals convert better; they are the quality benchmark

The first recommendation is therefore operational (work the uncontacted queue), not “pause ads.”

## What this prototype demonstrates

| Requirement | Where it lives |
|---|---|
| Classify the request | `classifier` node |
| RAG over a business knowledge base | `app/rag` + `knowledge_documents` |
| Structured CRM/ads analysis | Pandas tools + PostgreSQL |
| Root-cause diagnosis | `diagnostician` node (LLM or deterministic fallback) |
| Actionable recommendations | `recommender` node |
| Tool / API calling | Analysis, CRM, ads, notifications |
| Human-in-the-loop | LangGraph `interrupt_before=["human_approval"]` |
| Usable UI | Streamlit operations console: workspace, evidence, HITL queue |
| Errors and logging | try/except + Loguru |
| Demo script | [DEMO_GUIDE.md](DEMO_GUIDE.md) (Spanish + English) |

## Architecture

See [architecture.md](architecture.md) for the component diagram and the production discussion.

```
Streamlit UI → FastAPI → LangGraph agent → GPT-4o / DeepSeek / Claude + tools → PostgreSQL
```

Embeddings are stored as JSONB vectors; retrieval uses cosine similarity in Python. Docker Compose can start a `pgvector` Postgres image; a local Windows Postgres without the extension still works.

## Stack

- Python 3.11+, FastAPI, Streamlit, LangChain, LangGraph
- Chat models: GPT-4o, DeepSeek (`deepseek-chat`), or Claude 3.5 Sonnet. `LLM_PROVIDER=auto` tries **OpenAI → DeepSeek → Anthropic**
- OpenAI `text-embedding-3-small` (deterministic hash embeddings if `OPENAI_API_KEY` is missing)
- PostgreSQL (DBeaver for inspection)
- `pip install -r requirements.txt` (Poetry `pyproject.toml` is also present)
- Docker Compose for Postgres if you do not already have it locally

## Project layout

```
flyhire-agent/
├── app/                 # API, agent, tools, RAG, DB
├── frontend/            # Streamlit UI
├── data/                # playbooks + exported leads CSV
├── dbeaver-scripts/     # SQL for schema, seed, views, debug
├── docker/              # Compose + API Dockerfile
├── tests/
├── architecture.md
├── DEMO_GUIDE.md
├── dbeaver-guide.md
└── README.md
```

## Quick start

```bash
git clone https://github.com/<your-user>/flyhire-agent.git
cd flyhire-agent
python -m venv .venv
```

Activate the virtualenv, then:

```bash
pip install -r requirements.txt
cp .env.example .env
```

On Windows PowerShell use `copy .env.example .env`.

Put `OPENAI_API_KEY` and/or `DEEPSEEK_API_KEY` (and optionally `ANTHROPIC_API_KEY`) in `.env`. **Do not commit `.env`.** Without keys the deterministic diagnosis still runs from the same SQL metrics.

### Database option A — Docker

```bash
docker compose -f docker/docker-compose.yml up -d
```

### Database option B — local PostgreSQL (Windows / DBeaver)

Create `flyhire_db` as described in [dbeaver-guide.md](dbeaver-guide.md):

1. Run `dbeaver-scripts/00_setup_role_and_database.sql` as superuser `postgres`
2. Run `dbeaver-scripts/00b_grant_privileges.sql` on `flyhire_db`

Connection: host `localhost`, port `5432`, database `flyhire_db`, user `flyhire_user` / password `flyhire_pass`.

### Seed SolarTech (350 leads)

```bash
python -m app.db.seed
```

Verify: `SELECT COUNT(*) FROM leads;` → 350.

### Run API and UI (two terminals)

```bash
uvicorn app.main:app --reload --port 8000
```

```bash
streamlit run frontend/app.py
```

Open the Streamlit console. Click **Run SolarTech scenario**. Approve **one** action after the operator checkbox. Speaking script: [DEMO_GUIDE.md](DEMO_GUIDE.md).

You can also paste:

> We are spending $8,000 every month on advertising, but our sales team is struggling to follow up with leads. We currently have 350 leads in our CRM, but our appointment rate is low. I want to understand what is happening and what we should do to improve our results.

After approval, inspect `action_logs` and `interactions` in DBeaver.

## Design decisions

1. **HITL is in the graph, not only the UI.** FastAPI pauses the LangGraph run until `/api/approve`. A missed Streamlit click cannot silently mutate the CRM.
2. **Evidence before advice.** Analyzer and ads tools always run. The LLM (when present) has to work from those numbers plus retrieved playbooks.
3. **Simulated connectors, honest labels.** Email and budget moves are marked `simulated`. Follow-up tasks *do* write CRM rows so the demo is inspectable.
4. **DBeaver is part of the product story.** Views (`stale_leads`, `source_performance`) let a reviewer verify the diagnosis without trusting the chat.
5. **Fallback without API keys.** The assessment should still be runnable. Fallback text is built from the same metrics the LLM would see.

## Challenges

- LangGraph human interrupts need a checkpointer and a stable `thread_id`; in-memory `MemorySaver` is enough for a single-process demo and is the first thing to replace in production.
- Local Windows PostgreSQL may not include pgvector, so embeddings live in JSONB and RAG ranks with cosine similarity in Python instead of an IVFFlat/HNSW index.
- Mixing “agent with tools” and a **fixed** diagnostic DAG: free-form tool calling is great for exploration, a DAG is better for a 5–10 minute demo that must hit the same evidence every time. This repo uses a DAG with tools underneath.

## Tests

```bash
pytest
```

Database tests skip if Postgres is down.

## If this became a production platform

The assessment asks what would change for hundreds of businesses. Short version:

- Tenant isolation and RLS
- Durable checkpointer (Postgres/Redis)
- Real CRM/ads connectors and a secret vault
- Approval queues, roles, and four-eyes for budget changes
- Evaluation harness + tracing/cost limits
- Async workers for bulk writes and embedding jobs

Full write-up: [architecture.md](architecture.md).
