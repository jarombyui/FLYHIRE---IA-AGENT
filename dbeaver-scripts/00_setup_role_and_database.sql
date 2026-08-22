-- Step 1 of 3 (DBeaver as superuser `postgres`, database `postgres`).
-- Creates or resets the app role. Then run 00a_create_database.sql alone.
-- Preferred for programmers: `python -m app.db.bootstrap` (see SETUP.md).

DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'flyhire_user') THEN
    CREATE ROLE flyhire_user LOGIN PASSWORD 'flyhire_pass';
  ELSE
    ALTER ROLE flyhire_user WITH LOGIN PASSWORD 'flyhire_pass';
  END IF;
END
$$;
