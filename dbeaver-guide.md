# DBeaver + PostgreSQL

Programmers who only want to run the app: use **[SETUP.md](SETUP.md)** (Docker or `python -m app.db.bootstrap`). This page is for inspecting data in DBeaver.

Connection used by the app:

| Field | Value |
|---|---|
| Host | `localhost` |
| Port | `5432` |
| Database | `flyhire_db` |
| Username | `flyhire_user` |
| Password | `flyhire_pass` |

pgvector is **not** required. Embeddings are JSONB.

## Create role and database in DBeaver (if you did not use Docker/bootstrap)

Connect as superuser **`postgres`** to database **`postgres`**. Run **one file at a time** with Ctrl+Enter (not Execute SQL Script):

1. `dbeaver-scripts/00_setup_role_and_database.sql`
2. `dbeaver-scripts/00a_create_database.sql` — `CREATE DATABASE` must be alone
3. Reconnect to **`flyhire_db`** as `postgres` → `00b_grant_privileges.sql`

Then from the repo:

```bash
python -m app.db.seed
python -m app.db.verify
```

## Scripts

| File | Purpose |
|---|---|
| `00_setup_role_and_database.sql` | Role `flyhire_user` |
| `00a_create_database.sql` | Database `flyhire_db` |
| `00b_grant_privileges.sql` | Grants on `public` |
| `01_create_tables.sql` | Tables (also created by the Python seed) |
| `02_seed_data.sql` | SQL-only 350 leads (no embeddings) |
| `03_queries_debug.sql` | Funnel / HITL debug |
| `04_vector_queries.sql` | JSONB embeddings |
| `05_create_views.sql` | Demo views |

## After an approved action

```sql
SELECT COUNT(*) FROM leads;   -- 350
SELECT id, action_type, status, decided_by, executed_at
FROM action_logs ORDER BY created_at DESC LIMIT 5;
SELECT COUNT(*) FROM interactions WHERE type = 'task';
```
