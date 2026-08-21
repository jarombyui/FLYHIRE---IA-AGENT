# FlyHire Connect — DBeaver + PostgreSQL local (Windows, sin Docker)

PostgreSQL 18 ya está instalado como servicio `postgresql-x64-18`.
DBeaver se usa para crear el usuario/base, inspeccionar los 350 leads y ver `action_logs` después de una aprobación.

Esta máquina **no tiene pgvector**. Los embeddings van en `JSONB` y el RAG hace cosine en Python. El CRM sigue siendo PostgreSQL normal.

## 1. Crear usuario y base (una vez)

En DBeaver, conéctate como superusuario **`postgres`** a la base **`postgres`** (la conexión que ya usas en local).

1. Abre `dbeaver-scripts/00_setup_role_and_database.sql`
2. Ejecuta el script (Ctrl+Enter).
3. Si `CREATE DATABASE` dice *already exists*, ignóralo.
4. Cambia la conexión a la base **`flyhire_db`** (sigue como `postgres`) y ejecuta `dbeaver-scripts/00b_grant_privileges.sql`

Eso deja:

| Campo | Valor |
|---|---|
| Host | `localhost` |
| Port | `5432` |
| Database | `flyhire_db` |
| Username | `flyhire_user` |
| Password | `flyhire_pass` |

## 2. Segunda conexión en DBeaver (la de la app)

1. Nueva conexión → PostgreSQL
2. Host `localhost`, puerto `5432`
3. Database `flyhire_db`
4. User `flyhire_user` / Password `flyhire_pass`
5. Test connection → Finish

## 3. Sembrar SolarTech (350 leads)

En PowerShell, desde `flyhire-agent/`:

```powershell
cd flyhire-agent
python -m app.db.seed
```

En DBeaver (conexión `flyhire_user`):

```sql
SELECT COUNT(*) FROM leads;          -- 350
SELECT * FROM lead_summary;
SELECT * FROM stale_leads LIMIT 20;
SELECT * FROM source_performance;
SELECT * FROM ads_campaigns;
```

## 4. Scripts

| File | Purpose |
|---|---|
| `00_setup_role_and_database.sql` | Crea `flyhire_user` + `flyhire_db` (como `postgres`) |
| `00b_grant_privileges.sql` | Permisos en schema `public` |
| `01_create_tables.sql` | Tablas (también las crea el seed de Python) |
| `02_seed_data.sql` | Seed SQL alternativo |
| `03_queries_debug.sql` | Funnel, wasted spend, HITL |
| `04_vector_queries.sql` | Embeddings JSONB |
| `05_create_views.sql` | Vistas de demo |

## 5. Después de aprobar una acción en Streamlit

```sql
SELECT id, action_type, status, decided_by, executed_at
FROM action_logs
ORDER BY created_at DESC;

SELECT * FROM interactions ORDER BY occurred_at DESC LIMIT 25;
```
