# Demo guide (5–10 minutes)

FlyHire Connect · AI Business Operations Agent  
Audience: technical evaluators · speak in English · **do not** paste API keys or open `.env`

## One-line story

The model **diagnoses** an operations problem from live CRM and ads data; a **human approves** every sensitive write. Trust is the product — not replacing the sales team.

## Time map

| Time | Action | They should see |
|---|---|---|
| 0:00–1:00 | Four-box architecture | Streamlit → FastAPI → LangGraph → PostgreSQL |
| 1:00–2:00 | DBeaver | `SELECT COUNT(*) FROM leads;` = 350 |
| 2:00–3:00 | Step 1 of the UI | SolarTech tenant, API/DB online, operator name |
| 3:00–6:00 | Step 2 **Run SolarTech scenario**, then Continue | Steps 3–6: classify, CRM/ads, RAG, root cause |
| 6:00–8:00 | Step 7 review one action, type EXECUTE | Confirm screen + Step 8 audit |
| 8:00–10:00 | Production question | Multi-tenant, durable checkpointer, real connectors |

## Spoken script

**Open.** “SolarTech spends $8,000 a month on ads, has 350 leads, and a low appointment rate. The naive move is to cut ads. The agent has to show whether the bottleneck is media or follow-up.”

**Architecture.** “The UI never calls the LLM. It talks to FastAPI. FastAPI runs a LangGraph: classify → Pandas analysis → RAG → diagnose → recommend → **interrupt** until a human approves → execute a tool.”

**Data.** In DBeaver show `leads`, `ads_campaigns`, `knowledge_documents`, `action_logs`. “The New leads with a null `last_contacted_at` are the evidence, not a prompt trick.”

**UI.** Walk the **8-step rail**. Step 1 = operator + health. Step 2 = **Run SolarTech scenario**. Then Continue:

1. Step 3 **Classify** — intent
2. Step 4 **Analyze** — 350 leads, never contacted, wasted media
3. Step 5 **RAG** — playbooks
4. Step 6 **Diagnose** — follow-up first, do not cut ads yet
5. Step 7 **Approve one action** — checkbox, one tool
6. Step 8 **Audit** — trace + DBeaver SQL

**HITL.** “The dropdown does not execute. I review one action, then type EXECUTE. That is an ERP two-stage change-control pattern: review, confirm, named operator, one audit row.”

Approve the follow-up campaign (`create_follow_up_campaign`), then:

```sql
SELECT id, action_type, status, decided_by, executed_at
FROM action_logs ORDER BY created_at DESC LIMIT 5;

SELECT COUNT(*) FROM interactions WHERE type = 'task';
```

**Close — production question.** “For hundreds of businesses I would change: tenant isolation and RLS; a Postgres checkpointer instead of process memory; real CRM/ads connectors with OAuth and a secret vault; an approval queue with roles; evaluation plus cost tracing; async workers for bulk writes.”

## If something breaks

| Symptom | What you say | What you do |
|---|---|---|
| API offline | “The UI cannot hallucinate a diagnosis; the control plane is down.” | Start uvicorn from `flyhire-agent` |
| No LLM key / slow | “The deterministic fallback still uses SQL metrics.” | Continue; HITL is unchanged |
| Approve 404 | “Graph memory is in-process; I do not reload mid-decision.” | Re-run the scenario in the same process |

## Lines that score

- “The model proposes. The human disposes.”
- “Optimize to cost per appointment, not cost per lead.”
- “Cutting ads first hides the operations leak.”
- “Human approval lives in the graph, not only in the UI.”

## Scoring rubric → what you show

| They score | You show |
|---|---|
| AI engineering | LangGraph DAG + LLM + fallback |
| System architecture | UI / API / agent / tools / DB split |
| Problem-solving | Follow-up diagnosis, not “pause ads” |
| LLMs and agents | Classify, diagnose, recommend, interrupt |
| Software practices | Pydantic limits, CORS, tests, logging |
| Data and APIs | Pandas + PostgreSQL + ads table + CRM writes |
| Explaining decisions | This guide + `architecture.md` |
| Practical creativity | Wasted-media estimate + ERP-style decision queue |

## Commands

```powershell
cd flyhire-agent
uvicorn app.main:app --port 8000
streamlit run frontend/app.py
```

DBeaver: `localhost:5432` / `flyhire_db` / `flyhire_user` / `flyhire_pass`
