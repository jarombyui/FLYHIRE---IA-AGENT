-- Run in DBeaver as superuser `postgres`, database `flyhire_db`.
-- PostgreSQL 15+ does not grant public schema to application roles by default.

GRANT ALL PRIVILEGES ON DATABASE flyhire_db TO flyhire_user;
GRANT ALL ON SCHEMA public TO flyhire_user;
ALTER SCHEMA public OWNER TO flyhire_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO flyhire_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO flyhire_user;
