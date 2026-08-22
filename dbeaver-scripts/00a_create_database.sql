-- Run AFTER 00_setup_role_and_database.sql
-- Connect as `postgres` to database `postgres`.
-- DBeaver: select ONLY this statement and press Ctrl+Enter
-- (CREATE DATABASE cannot run inside a multi-statement transaction).
-- If it says "already exists", continue with 00b_grant_privileges.sql

CREATE DATABASE flyhire_db OWNER flyhire_user;
