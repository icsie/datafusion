-- Run manually in pgAdmin against the datafusion database.
-- Uses only the existing public schema.
-- Execute as the database/schema owner or a PostgreSQL administrator.
GRANT CONNECT ON DATABASE datafusion TO datafusion_app;
GRANT USAGE, CREATE ON SCHEMA public TO datafusion_app;

CREATE TABLE IF NOT EXISTS public.import_history (
    file text PRIMARY KEY,
    tb text NOT NULL UNIQUE,
    imported_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    rows bigint NOT NULL CHECK (rows >= 0),
    cols integer NOT NULL CHECK (cols > 0)
);

GRANT SELECT, INSERT, UPDATE, DELETE
    ON TABLE public.import_history TO datafusion_app;
