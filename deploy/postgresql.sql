\set ON_ERROR_STOP on

SELECT 'CREATE ROLE inspekcja_online_migrate LOGIN'
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'inspekcja_online_migrate')
\gexec

SELECT 'CREATE ROLE inspekcja_online_app LOGIN'
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'inspekcja_online_app')
\gexec

SELECT 'CREATE DATABASE inspekcja_online_test OWNER inspekcja_online_migrate'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'inspekcja_online_test')
\gexec

\connect inspekcja_online_test

BEGIN;
REVOKE ALL ON DATABASE inspekcja_online_test FROM PUBLIC;
GRANT CONNECT ON DATABASE inspekcja_online_test TO inspekcja_online_app;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO inspekcja_online_app;
ALTER DEFAULT PRIVILEGES FOR ROLE inspekcja_online_migrate IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO inspekcja_online_app;
ALTER DEFAULT PRIVILEGES FOR ROLE inspekcja_online_migrate IN SCHEMA public
    GRANT USAGE ON SEQUENCES TO inspekcja_online_app;
COMMIT;
