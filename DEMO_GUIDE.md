# Demo guide / Guía de presentación

FlyHire Connect · AI Business Operations Agent  
Audience: technical evaluators (AI Engineer assessment) · 8–10 minutes

Use this as a speaking script. Do **not** paste API keys. Do **not** open `.env` on screen.

---

## Español

### Historia en una frase

La IA **diagnostica** un problema de operaciones con datos reales del CRM y de ads; una **persona aprueba** la acción sensible. El producto es la **confianza**, no el reemplazo del equipo de ventas.

### Qué vas a demostrar (mapa de 8 minutos)

| Min | Qué haces | Qué deben ver |
|---|---|---|
| 0:00–1:00 | Arquitectura en 4 cajas | Streamlit → FastAPI → LangGraph → PostgreSQL |
| 1:00–2:00 | DBeaver | `SELECT COUNT(*) FROM leads;` = 350 |
| 2:00–3:00 | UI Workspace | Tenant SolarTech, API/DB online |
| 3:00–6:00 | **Run SolarTech scenario** | Clasificación, RAG, análisis, causa, 3 opciones, cola HITL |
| 6:00–8:00 | Aprobar **una** acción | Checkbox de operador + `action_logs` en DBeaver |
| 8:00–10:00 | Producción | Multi-tenant, checkpointer durable, conectores reales |

### Guion hablado

**Apertura.** “El caso es SolarTech: 8.000 dólares al mes en ads, 350 leads, tasa de citas baja. La tentación es cortar ads. El agente debe demostrar si el cuello de botella es media o follow-up.”

**Arquitectura.** “La UI no llama al LLM. Habla con FastAPI. FastAPI corre un grafo LangGraph: clasificar → analizar con Pandas → RAG → diagnosticar → recomendar → **interrupt** hasta que un humano aprueba → ejecutar tool.”

**Datos.** En DBeaver: `leads`, `ads_campaigns`, `knowledge_documents`, `action_logs`. “Los 180 New sin `last_contacted_at` son la evidencia, no un prompt.”

**UI.** Pulsa **Run SolarTech scenario**. No escribas el párrafo a mano salvo que quieran ver el chat.

Señala en pantalla:

1. **Intent** clasificado  
2. **Root cause** (follow-up, no recortar ads primero)  
3. **Evidence** numérica (350, never contacted, wasted media)  
4. Pestaña **Evidence**: gráficos de origen/estado  
5. Pestaña **Audit & trace**: pasos del agente  
6. **Decision queue**: una sola acción, riesgo, parámetros, checkbox, Approve

**HITL.** “Si apruebo sin el checkbox, el botón está deshabilitado. Eso es control de cambio estilo ERP: una transacción, un operador, un audit log.”

Aprueba la call list (`create_follow_up_campaign`). Luego DBeaver:

```sql
SELECT id, action_type, status, decided_by, executed_at
FROM action_logs ORDER BY created_at DESC LIMIT 5;

SELECT COUNT(*) FROM interactions WHERE type = 'task';
```

**Cierre — pregunta de producción.** “Para cientos de empresas cambiaría: aislamiento multi-tenant y RLS; checkpointer en Postgres, no memoria de proceso; conectores CRM/ads reales con OAuth y vault; cola de aprobaciones con roles; evals y tracing de costo; workers asíncronos para writes masivos.”

### Si algo falla

| Síntoma | Qué dices | Qué haces |
|---|---|---|
| API offline | “La UI no inventa el diagnóstico; depende del control plane.” | `uvicorn app.main:app --port 8000` desde `flyhire-agent` |
| LLM lento / sin clave | “El fallback determinista usa los mismos números de SQL.” | Sigue la demo; el HITL no cambia |
| Approve 404 | “La memoria del grafo es in-process; no recargo uvicorn a mitad.” | Repite el escenario y aprueba en la misma sesión |

### Frases que puntúan

- “La IA propone, el humano dispone.”  
- “Optimizamos a costo por cita, no a costo por lead.”  
- “Cortar ads primero esconde el fallo de operaciones.”  
- “HITL está en el grafo, no solo en un botón de la UI.”

---

## English

### One-line story

The model **diagnoses** an operations problem from live CRM and ads data; a **human approves** every sensitive write. Trust is the product — not replacing the sales team.

### 8-minute map

| Time | Action | They should see |
|---|---|---|
| 0:00–1:00 | Four-box architecture | Streamlit → FastAPI → LangGraph → PostgreSQL |
| 1:00–2:00 | DBeaver | `SELECT COUNT(*) FROM leads;` = 350 |
| 2:00–3:00 | Workspace UI | SolarTech tenant, API/DB status |
| 3:00–6:00 | **Run SolarTech scenario** | Classify, RAG, analysis, cause, 3 options, HITL queue |
| 6:00–8:00 | Approve **one** action | Operator checkbox + `action_logs` in DBeaver |
| 8:00–10:00 | Production | Multi-tenant, durable checkpointer, real connectors |

### Spoken script

**Open.** “SolarTech spends $8,000 a month on ads, has 350 leads, and a low appointment rate. The naive move is to cut ads. The agent has to show whether the bottleneck is media or follow-up.”

**Architecture.** “The UI never calls the LLM. It talks to FastAPI. FastAPI runs a LangGraph: classify → Pandas analysis → RAG → diagnose → recommend → **interrupt** until a human approves → execute a tool.”

**Data.** In DBeaver show `leads`, `ads_campaigns`, `knowledge_documents`, `action_logs`. “The New leads with a null `last_contacted_at` are the evidence, not a prompt trick.”

**UI.** Click **Run SolarTech scenario**. Point to:

1. Classified **intent**  
2. **Root cause** (follow-up first, do not cut ads yet)  
3. Numeric **evidence**  
4. **Evidence** tab charts  
5. **Audit & trace** control-plane steps  
6. **Decision queue**: one action, risk, params, confirmation, Approve

**HITL.** “Approve is disabled until the operator checkbox is on. That is an ERP change-control pattern: one transaction, one named operator, one audit row.”

Approve the follow-up campaign, then SQL:

```sql
SELECT id, action_type, status, decided_by, executed_at
FROM action_logs ORDER BY created_at DESC LIMIT 5;

SELECT COUNT(*) FROM interactions WHERE type = 'task';
```

**Close — production question.** “For hundreds of businesses I would change: tenant isolation and RLS; a Postgres checkpointer instead of process memory; real CRM/ads connectors with OAuth and a secret vault; an approval queue with roles; evaluation plus cost tracing; async workers for bulk writes.”

### If something breaks

| Symptom | What you say | What you do |
|---|---|---|
| API offline | “The UI cannot hallucinate a diagnosis; the control plane is down.” | Start uvicorn from `flyhire-agent` |
| No LLM key / slow | “The deterministic fallback still uses SQL metrics.” | Continue; HITL is unchanged |
| Approve 404 | “Graph memory is in-process; I do not reload mid-decision.” | Re-run the scenario in the same process |

### Lines that score

- “The model proposes. The human disposes.”  
- “Optimize to cost per appointment, not cost per lead.”  
- “Cutting ads first hides the operations leak.”  
- “Human approval lives in the graph, not only in the UI.”

---

## Mapping to the scoring rubric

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

## Commands (both languages)

```powershell
cd flyhire-agent
uvicorn app.main:app --port 8000
streamlit run frontend/app.py
```

DBeaver: `localhost:5432` / `flyhire_db` / `flyhire_user` / `flyhire_pass`
