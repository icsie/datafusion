-- Manual setup only. This file is NOT executed by the project.
-- Use pgAdmin Query Tool with a PostgreSQL administrator account.
-- This is a one-time setup script, not an idempotent migration.
-- Replace the sample password before executing block A.

-- =====================================================================
-- BLOCK A: Connect Query Tool to the existing "postgres" database.
-- Enable auto-commit. Execute each statement separately.
-- CREATE DATABASE cannot run inside a transaction block.
-- =====================================================================

CREATE ROLE datafusion_app
    LOGIN
    PASSWORD 'replace_with_a_strong_unique_password'
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION;

-- The administrator executing this statement remains the database owner.
CREATE DATABASE datafusion
    WITH ENCODING = 'UTF8'
    TEMPLATE = template0;

REVOKE ALL ON DATABASE datafusion FROM PUBLIC;
GRANT CONNECT ON DATABASE datafusion TO datafusion_app;

-- =====================================================================
-- BLOCK B: Open a NEW Query Tool connected to "datafusion" as the same
-- administrator. Select and execute ONLY the statements below.
-- Do not execute the entire file against either database.
-- =====================================================================

-- Use the existing public schema; do not create any new schemas.
ALTER ROLE datafusion_app IN DATABASE datafusion
    SET search_path = public;

-- Grant access to every existing non-system schema in this database.
-- System schemas are intentionally excluded.
-- Default privileges below cover future objects created by the role
-- executing this block only. Run equivalent default grants as each other
-- object-creating role if needed. New schemas require rerunning this block.
DO $grant_access$
DECLARE
    target_schema text;
BEGIN
    FOR target_schema IN
        SELECT nspname
        FROM pg_namespace
        WHERE nspname NOT LIKE 'pg\_%' ESCAPE '\'
          AND nspname <> 'information_schema'
    LOOP
        EXECUTE format('GRANT ALL PRIVILEGES ON SCHEMA %I TO datafusion_app', target_schema);
        EXECUTE format('GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA %I TO datafusion_app', target_schema);
        EXECUTE format('GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA %I TO datafusion_app', target_schema);
        EXECUTE format('GRANT ALL PRIVILEGES ON ALL ROUTINES IN SCHEMA %I TO datafusion_app', target_schema);
        EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA %I GRANT ALL PRIVILEGES ON TABLES TO datafusion_app', target_schema);
        EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA %I GRANT ALL PRIVILEGES ON SEQUENCES TO datafusion_app', target_schema);
        EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA %I GRANT ALL PRIVILEGES ON FUNCTIONS TO datafusion_app', target_schema);
        EXECUTE format('ALTER DEFAULT PRIVILEGES IN SCHEMA %I GRANT USAGE ON TYPES TO datafusion_app', target_schema);
    END LOOP;
END;
$grant_access$;

-- Grants do not transfer ownership: altering/dropping objects owned by
-- another role still requires that owner's privileges.
