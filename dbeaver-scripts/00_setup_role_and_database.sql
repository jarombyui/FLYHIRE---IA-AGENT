-- Run in DBeaver as superuser `postgres`, database `postgres`.
-- Execute THIS file first (Ctrl+Enter is fine).

DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'flyhire_user') THEN
    CREATE ROLE flyhire_user LOGIN PASSWORD 'flyhire_pass';
  ELSE
    ALTER ROLE flyhire_user WITH LOGIN PASSWORD 'flyhire_pass';
  END IF;
END
$$;
