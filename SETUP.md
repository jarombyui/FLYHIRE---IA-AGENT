# Database setup (extra options)

The **fast path** is in [README.md](README.md): Docker → `python -m app.db.seed` → API + UI.

Use this file only if you do **not** use Docker.

The app expects `postgresql://flyhire_user:flyhire_pass@localhost:5432/flyhire_db`.

Tables and the 350 leads are created by **`python -m app.db.seed`**. SQL under `dbeaver-scripts/` is optional.

---

| Field | Value |
|---|---|
| Host | `localhost` |
| Port | `5432` |
| Database | `flyhire_db` |
| User | `flyhire_user` |
| Password | `flyhire_pass` |
| URL | `postgresql://flyhire_user:flyhire_pass@localhost:5432/flyhire_db` |

Tables and the 350 SolarTech leads are created by **`python -m app.db.seed`** (`app/db/seed.py`). That is the source of truth. SQL under `dbeaver-scripts/` is for inspection or a DBeaver-only fallback.

---

## Path A — Docker (recommended)

Requires Docker Desktop. If port **5432** is already used by a local PostgreSQL, stop that service or change the compose port to `5433:5432` and set `DATABASE_URL` accordingly.

```bash
cd flyhire-agent
cp .env.example .env          # Windows: copy .env.example .env
docker compose up -d
python -m venv .venv
```

Activate `.venv`, then:

```bash
pip install -r requirements.txt
python -m app.db.seed
python -m app.db.verify
```

`verify` must print `leads 350` and `knowledge_documents >= 8`.

Then:

```bash
uvicorn app.main:app --port 8000
streamlit run frontend/app.py
```

Compose file: `docker-compose.yml` (vanilla `postgres:16`, no pgvector required).

---

## Path B — Local PostgreSQL already installed

1. Copy `.env.example` → `.env`.
2. Set the superuser URL (the password you chose when installing PostgreSQL):

```env
POSTGRES_ADMIN_URL=postgresql://postgres:YOUR_PASSWORD@localhost:5432/postgres
DATABASE_URL=postgresql://flyhire_user:flyhire_pass@localhost:5432/flyhire_db
```

3. Create role + database, then seed:

```bash
python -m app.db.bootstrap
python -m app.db.seed
python -m app.db.verify
```

`bootstrap` lives in `app/db/bootstrap.py`. It uses `AUTOCOMMIT` so `CREATE DATABASE` works (DBeaver often fails this if you run a whole script as one transaction).

---

## Path C — DBeaver only (no Python bootstrap)

Connect as superuser `postgres` to database `postgres`. Run **one statement at a time** (Ctrl+Enter), not “Execute SQL Script”:

1. `dbeaver-scripts/00_setup_role_and_database.sql` — role `flyhire_user`
2. `dbeaver-scripts/00a_create_database.sql` — database `flyhire_db`
3. Reconnect to `flyhire_db` as `postgres` → `dbeaver-scripts/00b_grant_privileges.sql`

Then either:

- **Preferred:** `python -m app.db.seed` (Faker names + knowledge embeddings), or
- SQL-only: `01_create_tables.sql` → `02_seed_data.sql` → `05_create_views.sql`  
  (SQL seed does **not** insert embeddings; RAG will be empty until you run `python -m app.rag.knowledge_base`.)

App connection in DBeaver: `flyhire_db` / `flyhire_user` / `flyhire_pass`.

---

## What `python -m app.db.seed` does

File: `app/db/seed.py`

1. `DROP` / `CREATE` tables from SQLAlchemy models (`app/db/models.py`)
2. Create views `lead_summary`, `stale_leads`, `source_performance`
3. Insert SolarTech (`companies.ops_settings.follow_up_sla_hours = 24`)
4. Insert 2 ads campaigns ($5,000 Google / $3,000 Meta)
5. Insert **350 leads** (180 New never contacted)
6. Insert interactions for contacted+ leads
7. Ingest 8 playbooks from `data/knowledge_docs.json` into `knowledge_documents`

If the database does not exist, seed exits with a message pointing at this file.

---

## Sanity queries

```sql
SELECT COUNT(*) FROM leads;                 -- 350
SELECT COUNT(*) FROM ads_campaigns;         -- 2
SELECT COUNT(*) FROM knowledge_documents;   -- 8
SELECT COUNT(*) FROM leads WHERE last_contacted_at IS NULL;
```

---

## Common failures

| Symptom | Cause | Fix |
|---|---|---|
| `password authentication failed for flyhire_user` | Role missing or old password | Path B bootstrap or Path C `00` |
| `database "flyhire_db" does not exist` | Role created, DB not created | `00a_create_database.sql` or bootstrap |
| `CREATE DATABASE` error 25001 in DBeaver | Whole script in one transaction | Run `00a` alone with Ctrl+Enter |
| Port 5432 already allocated | Local Postgres + Docker | Use one of them, or map `5433:5432` |
| Seed OK but RAG empty | SQL-only seed | `python -m app.rag.knowledge_base` |
| `pgvector` / `vector` extension | Not installed on Windows | Ignore; embeddings are JSONB |
