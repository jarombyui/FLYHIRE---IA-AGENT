# FlyHire Connect — AI Business Operations Agent

Human-centric operations agent for the FlyHire Connect AI Engineer assessment.

The agent classifies a business request, retrieves playbooks (RAG), analyzes CRM and ads data, diagnoses a cause, and proposes actions. **A person must approve every sensitive write.**

> AI analyzes. Humans decide. Trust is the product.

**Need:** Python 3.11+ and either **Docker Desktop** or a local **PostgreSQL**. An LLM key is optional (the demo still diagnoses from SQL).

---

## Run and test (fast path)

From the repository root (`flyhire-agent/`):

```bash
python -m venv .venv
```

Activate `.venv`, then:

```bash
pip install -r requirements.txt
cp .env.example .env
```

Windows PowerShell: `copy .env.example .env`

```bash
docker compose up -d
python -m app.db.seed
python -m app.db.verify
```

`verify` should report **350 leads**. Optional: put `OPENAI_API_KEY` in `.env` (never commit `.env`).

Two terminals:

```bash
uvicorn app.main:app --port 8000
```

```bash
streamlit run frontend/app.py
```

Open **http://localhost:8501**

1. Confirm API / PostgreSQL are online  
2. Click **Run SolarTech scenario**  
3. Read the diagnosis (follow-up bottleneck, not “cut ads”)  
4. In the decision queue, pick **one** action, confirm, type **EXECUTE** if asked, then approve  
5. Optional: in DBeaver, `SELECT COUNT(*) FROM leads;` → 350 and check `action_logs`

No Docker? Local PostgreSQL or DBeaver scripts: **[SETUP.md](SETUP.md)**.  
8-minute speaking script: **[DEMO_GUIDE.md](DEMO_GUIDE.md)**.

```bash
pytest
```

---

## Assessment deliverables

| # | Deliverable | Where |
|---|---|---|
| 1 | Working application | This repo — FastAPI `:8000` + Streamlit `:8501` after the commands above |
| 2 | GitHub repository | Push this folder (source + setup). Do not push `.env` |
| 3 | Architecture diagram | [architecture.md](architecture.md) (Mermaid: UI → API → agent → tools → PostgreSQL) |
| 4 | README | This file — approach, architecture, stack, models, data, decisions, challenges, production |

---

## Approach

SolarTech spends **$8,000 / month** on ads, has **350 CRM leads**, and a low appointment rate. Cutting ads is the naive move. This prototype treats it as an **operations diagnosis**.

1. A fixed LangGraph path always hits the same evidence (classify → analyze → retrieve → diagnose → recommend).  
2. CRM and ads metrics come from **tools against PostgreSQL**, not from the model’s memory.  
3. The LLM writes the diagnosis from those numbers plus retrieved playbooks.  
4. LangGraph **interrupts** before any CRM or ads write (HITL).  
5. Streamlit is an operations console: workspace, evidence, one-action decision queue, audit.

Seeded data makes the cause visible in SQL: many `New` leads have no `last_contacted_at` while paid media still fills the pipe.

---

## System architecture

```
Streamlit UI → FastAPI → LangGraph agent → GPT-4o / DeepSeek / Claude + tools → PostgreSQL
```

- The UI never calls the LLM. It talks to FastAPI.  
- FastAPI hosts the agent (`/api/chat`, `/api/approve`).  
- Tools read and write PostgreSQL (CRM, ads, `action_logs`).  
- Knowledge embeddings are JSONB; RAG ranks with cosine similarity in Python (no pgvector required).

Full diagrams: [architecture.md](architecture.md).

```mermaid
flowchart LR
    UI[Streamlit] --> API[FastAPI]
    API --> G[LangGraph]
    G --> LLM[GPT-4o / DeepSeek]
    G --> T[Tools]
    T --> PG[(PostgreSQL)]
```

---

## Technologies used

| Layer | Choice |
|---|---|
| Language | Python 3.11+ |
| API | FastAPI, Pydantic |
| UI | Streamlit, Plotly |
| Agent | LangChain, LangGraph |
| Database | PostgreSQL, SQLAlchemy |
| Analysis | Pandas, NumPy |
| Logging | Loguru (`logs/`) |
| Tests | pytest |

---

## AI model(s) used

Set in `.env` (`LLM_PROVIDER`). `auto` tries **OpenAI → DeepSeek → Anthropic**.

| Role | Default | Notes |
|---|---|---|
| Chat | `gpt-4o` | Classifier, diagnostician, recommender |
| Chat fallback | `deepseek-chat` | OpenAI-compatible API |
| Chat fallback | Claude 3.5 Sonnet | If `ANTHROPIC_API_KEY` is set |
| Embeddings | `text-embedding-3-small` | OpenAI; hash vectors if no key |

Without a chat key the same SQL metrics still produce a deterministic diagnosis.

---

## Database and knowledge architecture

**PostgreSQL (app user `flyhire_user` / `flyhire_db`)**

| Table | Role |
|---|---|
| `companies` | SolarTech, $8,000 ads budget, optional SLA in `ops_settings` |
| `leads` | 350 rows (assessment mix) |
| `interactions` | Follow-up history; new `task` rows after approval |
| `ads_campaigns` | Google $5,000 / Facebook $3,000 |
| `knowledge_documents` | Playbooks + 1536-d embeddings (JSONB) |
| `action_logs` | proposed / executed / rejected |

Playbooks: `data/knowledge_docs.json`. They are **not** tenant CRM facts. Tenant facts always come from SQL tools.

Create DB + seed: [SETUP.md](SETUP.md). Inspect: [dbeaver-guide.md](dbeaver-guide.md).

---

## Important design decisions

1. **HITL lives in the graph**, not only in the UI. FastAPI pauses until `/api/approve`.  
2. **Evidence before advice.** Analyzer and ads tools always run.  
3. **Fixed DAG**, not free-form ReAct, so an 8-minute demo hits the same funnel math.  
4. **Closed action catalog.** The model cannot invent writes.  
5. **Simulated ads/email**, labeled as simulated. CRM follow-up tasks *do* write rows.  
6. **Deterministic fallback** if API keys are missing.  
7. **Operator name** is written to `action_logs.decided_by` (audit, not a login system).

---

## Challenges encountered

- LangGraph interrupts need a checkpointer and a stable `thread_id`. In-process `MemorySaver` is enough for a single-process demo; a uvicorn reload drops pending approvals.  
- Stock Windows PostgreSQL often has no pgvector — embeddings are JSONB and RAG ranks in Python.  
- Exploratory “agent with tools” vs a **repeatable** diagnostic path: a DAG is the right tradeoff for this assessment.

---

## How this would change in production

If this served **hundreds of businesses**:

- Multi-tenant isolation and PostgreSQL row-level security  
- Durable LangGraph checkpointer (Postgres/Redis), not process memory  
- Real CRM/ads connectors, secrets in a vault, scoped OAuth  
- Approval queues, roles, and four-eyes for budget changes  
- Evaluation harness, tracing, and per-tenant cost limits  
- Async workers for bulk CRM writes and embedding jobs  

Detail: [architecture.md](architecture.md).

---

## Repository layout

```
app/                 API, LangGraph agent, tools, RAG, seed
frontend/            Streamlit console
data/                Playbooks + sample leads CSV
dbeaver-scripts/     Optional SQL for reviewers
docker-compose.yml   PostgreSQL 16
SETUP.md             Docker / local Postgres / DBeaver
DEMO_GUIDE.md        Demo script (EN + ES)
architecture.md      Diagrams + production write-up
```

## Push to GitHub

This folder is the Git repo. After you create an empty GitHub repository:

```bash
git remote add origin https://github.com/<your-user>/<your-repo>.git
git add .
git status
git commit -m "FlyHire Connect AI Business Operations Agent"
git push -u origin main
```

Do not commit `.env`. Reviewers clone that URL and follow **Run and test** above.
