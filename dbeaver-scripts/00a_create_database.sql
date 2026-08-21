-- Run AFTER 00_setup_role_and_database.sql
-- DBeaver: connect as `postgres` to database `postgres`.
-- Select this single statement and press Ctrl+Enter (not "Execute SQL Script").
-- If it says "already exists", ignore it and continue with 00b_grant_privileges.sql

CREATE DATABASE flyhire_db OWNER flyhire_user;
