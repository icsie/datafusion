# Data Fusion

Import local CSV files into PostgreSQL with pandas and SQLAlchemy, automatic encoding detection, and import history tracking.

## Features

- Detect CSV encodings, including Big5/CP950, and create UTF-8 copies before importing.
- Use each filename as its table name and Excel-style column names (`a`, `b`, ..., `z`, `aa`, `ab`, ...).
- Skip previously imported filenames and record import timestamps and dimensions.
- Commit each file independently, rolling back failed imports without overwriting existing tables.
- Set up a Python virtual environment from PowerShell and run imports through a batch file.

## Requirements

- Windows with PowerShell
- Python 3.10 or later
- PostgreSQL and pgAdmin
- Internet access to install Python dependencies

## Repository structure

```text
datafusion/
|-- data/                  # Local CSV files; excluded from Git
|   `-- utf8/              # Generated UTF-8 copies; excluded from Git
|-- sql/
|   |-- create_db.sql      # Manual database, role, and privilege setup
|   `-- create_table.sql   # Manual import history table setup
|-- .env.example           # Example connection and encoding settings
|-- .env.local             # Local settings; excluded from Git
|-- .gitignore
|-- import_data.py         # CSV importer
|-- requirements.txt       # Python dependencies
|-- run.bat                # Run imports with the virtual environment
|-- venv.ps1               # Create/activate the environment and install dependencies
`-- README.md
```

## Setup

### 1. Configure local settings

Open PowerShell in the project directory. In VS Code, press **Ctrl+`** to open the integrated terminal.

```powershell
Copy-Item .env.example .env.local
New-Item -ItemType Directory -Path data -Force
```

Edit `.env.local` with your PostgreSQL connection settings. Use the same password when creating the application role in the next step. Existing process environment variables take precedence over `.env.local`.

| Variable | Example | Description |
| --- | --- | --- |
| `PGHOST` | `localhost` | PostgreSQL hostname |
| `PGPORT` | `5432` | PostgreSQL port |
| `PGDATABASE` | `datafusion` | Database name |
| `PGUSER` | `datafusion_app` | Application role |
| `PGPASSWORD` | `replace_with_a_strong_unique_password` | Replace with your own password |
| `PGSSLMODE` | `prefer` | Local connection example; configure for your server's TLS requirements |
| `CSV_ENCODING` | `auto` | Automatic detection, or an explicit encoding such as `cp950` or `big5` |

### 2. Initialize PostgreSQL manually

SQL scripts are provided for manual execution in pgAdmin. Neither the environment setup nor the importer executes these scripts.

1. Connect to PostgreSQL with an administrator that can create databases and roles.
2. Open Query Tool for the existing `postgres` database and load `sql/create_db.sql`.
3. Replace the sample password in **Block A**. Enable auto-commit and execute each statement in that block separately. `CREATE DATABASE` cannot run inside a transaction.
4. Refresh the database list and open a new Query Tool connected to **datafusion**, using the same administrator.
5. Execute only **Block B** in that window. Do not execute the entire script against either database.
6. In the **datafusion** Query Tool, execute `sql/create_table.sql` to create `public.import_history` and grant the required access.

`create_db.sql` is a one-time setup script; it is not safe to rerun in full after the database and role exist. `create_table.sql` can be rerun to grant access and create a missing history table; it does not migrate an existing table definition.

The administrator retains database ownership. The application role has no superuser, database creation, or role creation privileges. Imports use the existing `public` schema; no additional schemas are created.

Block B grants access to all existing non-system schemas and their tables, sequences, and routines. Default privileges apply to future objects created by the administrator executing that block. Other object-creating roles require their own default privilege settings, and newly added schemas require additional grants. Grants do not transfer ownership or permit altering and dropping objects owned by another role.

### 3. Prepare the Python environment

```powershell
.\venv.ps1
```

This creates `.venv` if needed, activates it in the current PowerShell session, and installs `requirements.txt`. Run it again after dependencies change. To activate an existing environment without reinstalling dependencies:

```powershell
.\.venv\Scripts\Activate.ps1
```

If your PowerShell execution policy blocks local scripts, you can allow them for the current session, subject to your organization's policy:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
```

## Import CSV files

Place CSV files directly in `data/`, then run:

```powershell
.\run.bat
```

`run.bat` uses `.venv\Scripts\python.exe` directly. It does not create the environment, install dependencies, or require prior activation. You can also run `python import_data.py` in an activated environment.

### Input and encoding

- Files must use comma delimiters and include a header row. The header is consumed as column metadata and is not imported as a data row.
- Only files directly inside `data/` with a `.csv` extension are processed; subdirectories are excluded.
- With `CSV_ENCODING=auto`, the importer first checks UTF-8, then detects other encodings, including Big5/CP950. Decoding is strict; invalid characters are not silently replaced.
- Encoding detection can be ambiguous. Set an explicit encoding such as `CSV_ENCODING=cp950` when the detected result is incorrect.
- Each pending file is converted to UTF-8 without a BOM at `data/utf8/<filename>` before pandas reads it. Original files remain unchanged. Generated copies may remain after a failed import and are overwritten on retry.
- The complete file is loaded into memory. Ensure sufficient memory is available for your input files.

### Table and column names

Each table is created in `public`, using the filename without its extension. For example, `p26a.csv` becomes `public.p26a`. Filename spelling and case are preserved; handwritten SQL must double-quote names containing uppercase letters or special characters.

Table names must fit within PostgreSQL's 63-byte UTF-8 identifier limit. `import_history` is reserved for the import log. Existing destination tables are never overwritten.

Columns are renamed by position using lowercase Excel-style names: `a`, `b`, ..., `z`, `aa`, `ab`, and so on. Original CSV headers are not stored as database column names. pandas infers the data types.

### Import history and retries

`public.import_history` records each successful import:

| Column | Description |
| --- | --- |
| `file` | Original filename, including its extension; primary key |
| `tb` | Destination table name; unique |
| `imported_at` | Timestamp generated by PostgreSQL |
| `rows` | Number of imported DataFrame rows |
| `cols` | Number of imported DataFrame columns |

A filename already in the history is skipped, even if its contents have changed. Renaming a file makes it a new import. Previously imported files are not reconverted, and existing tables are not automatically renamed.

Table creation, data insertion, and history insertion share one transaction per file. A failed import is rolled back, and processing continues with the remaining files. Concurrent importers are serialized through a lock on the history table. The process returns a nonzero exit code if any import fails.

Deleting a history entry alone does not enable reimporting into an existing destination table. Review and handle both the history entry and destination table before retrying.

## Troubleshooting

**Connection failure:** Check the reported host, port, database, user, and PostgreSQL error. Verify that PostgreSQL is running and that credentials, `pg_hba.conf`, and SSL settings permit the connection. Check for terminal environment variables overriding `.env.local`. Do not share passwords when reporting errors.

**Permission denied for schema public:** Connect to **datafusion** in pgAdmin as the database/schema owner or an administrator and execute:

```sql
GRANT USAGE, CREATE ON SCHEMA public TO datafusion_app;
```

**Missing import history table:** Execute `sql/create_table.sql` manually against **datafusion**.

**Incorrectly decoded text:** Set `CSV_ENCODING` to the known source encoding and retry a file that has not yet been imported.

## Local files and version control

Git excludes `data/`, `.env.local` and other local environment files, virtual environments, Python caches, build artifacts, PostgreSQL backups, and local password files. `.env.example` is tracked and must contain example values only. Create `data/` locally after cloning the repository.
