"""Import local CSV files into PostgreSQL; run manually via run.bat."""

from __future__ import annotations

import os
from pathlib import Path
import re
import sys

import pandas as pd
from charset_normalizer import from_bytes
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, text


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"


def report_connection_error(error: Exception) -> None:
    """Show the driver's reason without exposing connection credentials."""
    original = getattr(error, "orig", error)
    reason = str(original)
    password = os.getenv("PGPASSWORD")
    if password:
        reason = reason.replace(password, "[REDACTED]")
    reason = re.sub(r"(?i)(postgres(?:ql)?(?:\+\w+)?://)[^\s]+", r"\1[REDACTED]", reason)
    print(f"Setup/connection failed: {type(error).__name__}", file=sys.stderr)
    print(reason, file=sys.stderr)
    print(
        "Check PGHOST/PGPORT and whether PostgreSQL is running; then verify "
        "PGDATABASE, PGUSER, PGPASSWORD and the server's pg_hba.conf/SSL settings. "
        "Existing terminal environment variables take precedence over .env.local.",
        file=sys.stderr,
    )


def table_name(filename: str) -> str:
    """Use the filename without its extension, preserving spelling and case."""
    name = Path(filename).stem
    if not name or len(name.encode("utf-8")) > 63 or "\x00" in name:
        raise ValueError("Filename must produce a valid PostgreSQL identifier of at most 63 UTF-8 bytes")
    if name == "import_history":
        raise ValueError("import_history is reserved for the import log")
    return name


def column_name(index: int) -> str:
    """Return zero-based Excel-style column names: a, ..., z, aa, ... ."""
    result = ""
    number = index + 1
    while number:
        number, remainder = divmod(number - 1, 26)
        result = chr(ord("a") + remainder) + result
    return result


def report_import_error(filename: str, error: Exception) -> None:
    """Report PostgreSQL's primary message without SQL or bound CSV values."""
    original = getattr(error, "orig", error)
    sqlstate = getattr(original, "sqlstate", None)
    diagnostic = getattr(original, "diag", None)
    primary = getattr(diagnostic, "message_primary", None)
    # Driver primary messages omit SQL statements and bound parameters.
    # Avoid str(SQLAlchemyError), which can contain the entire CSV insert.
    if primary:
        reason = primary
    elif isinstance(error, (UnicodeError, LookupError)):
        reason = "Cannot decode CSV. Check CSV_ENCODING in .env.local."
    elif isinstance(error, pd.errors.EmptyDataError):
        reason = "CSV has no columns to parse."
    elif isinstance(error, pd.errors.ParserError):
        reason = "CSV parsing failed. Check delimiters, quotes and row structure."
    elif isinstance(error, ValueError):
        reason = "Invalid CSV/table configuration; check encoding, column names and existing target tables."
    else:
        reason = "No database diagnostic available. Check database access and CSV structure."
    password = os.getenv("PGPASSWORD")
    if password:
        reason = reason.replace(password, "[REDACTED]")
    state = f" [SQLSTATE {sqlstate}]" if sqlstate else ""
    print(
        f"FAIL {filename}: {type(error).__name__}{state}; transaction rolled back.\n"
        f"Reason: {reason}",
        file=sys.stderr,
    )


def utf8_csv(path: Path) -> Path:
    """Decode strictly and save a UTF-8 copy, keeping the source unchanged."""
    raw = path.read_bytes()
    configured = os.getenv("CSV_ENCODING", "auto").strip()
    if configured and configured.lower() != "auto":
        encoding = configured
        decoded = raw.decode(encoding)
    else:
        try:
            decoded = raw.decode("utf-8-sig")
            encoding = "utf-8-sig"
        except UnicodeDecodeError:
            match = from_bytes(raw).best()
            if match is None:
                raise ValueError("Cannot detect CSV encoding; set CSV_ENCODING explicitly")
            encoding = match.encoding
            # CP950 includes common Taiwanese extensions to Big5.
            if encoding.lower().replace("-", "_") in {"big5", "big5hkscs", "cp950"}:
                try:
                    decoded = raw.decode("cp950")
                    encoding = "cp950"
                except UnicodeDecodeError:
                    decoded = raw.decode(encoding)
            else:
                decoded = raw.decode(encoding)
    decoded = decoded.removeprefix("\ufeff")
    output_dir = DATA_DIR / "utf8"
    output_dir.mkdir(exist_ok=True)
    output = output_dir / path.name
    output.write_text(decoded, encoding="utf-8", newline="")
    print(f"ENCODING {path.name}: {encoding} -> UTF-8 ({output})")
    return output


def main() -> int:
    load_dotenv(ROOT / ".env.local")
    if not DATA_DIR.is_dir():
        print(f"Create the data directory first: {DATA_DIR}", file=sys.stderr)
        return 1

    files = sorted(
        (path for path in DATA_DIR.iterdir() if path.is_file() and path.suffix.lower() == ".csv"),
        key=lambda path: path.name,
    )
    if not files:
        print(f"No CSV files found in {DATA_DIR}")
        return 0

    required = ("PGHOST", "PGPORT", "PGDATABASE", "PGUSER", "PGPASSWORD")
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        print(f"Missing settings in .env.local or environment: {', '.join(missing)}", file=sys.stderr)
        return 1

    engine = None
    imported = skipped = failed = 0
    try:
        print(
            "Connecting: "
            f"host={os.environ['PGHOST']!r}, port={os.environ['PGPORT']!r}, "
            f"database={os.environ['PGDATABASE']!r}, user={os.environ['PGUSER']!r}, "
            f"sslmode={os.getenv('PGSSLMODE', 'prefer')!r}"
        )
        url = URL.create(
            "postgresql+psycopg",
            username=os.environ["PGUSER"],
            password=os.environ["PGPASSWORD"],
            host=os.environ["PGHOST"],
            port=int(os.environ["PGPORT"]),
            database=os.environ["PGDATABASE"],
            query={"sslmode": os.getenv("PGSSLMODE", "prefer")},
        )
        engine = create_engine(url, hide_parameters=True)
        with engine.connect() as connection:
            if connection.execute(text("SELECT to_regclass('public.import_history')")).scalar_one() is None:
                print("Run sql/create_table.sql manually in pgAdmin first.", file=sys.stderr)
                return 1

        for path in files:
            try:
                with engine.begin() as connection:
                    # Serialize importers so the check, table creation and history
                    # insert remain atomic even if two processes run together.
                    connection.execute(text("LOCK TABLE public.import_history IN SHARE ROW EXCLUSIVE MODE"))
                    exists = connection.execute(
                        text("SELECT 1 FROM public.import_history WHERE file = :file"),
                        {"file": path.name},
                    ).first()
                    if exists:
                        skipped += 1
                        print(f"SKIP {path.name} (already in import_history)")
                        continue

                    normalized = utf8_csv(path)
                    frame = pd.read_csv(normalized, encoding="utf-8")
                    frame.columns = [column_name(index) for index in range(len(frame.columns))]
                    target = table_name(path.name)
                    frame.to_sql(
                        target, connection, schema="public", if_exists="fail",
                        index=False, chunksize=1000,
                    )
                    connection.execute(
                        text(
                            "INSERT INTO public.import_history (file, tb, rows, cols) "
                            "VALUES (:file, :tb, :rows, :cols)"
                        ),
                        {"file": path.name, "tb": target, "rows": len(frame), "cols": len(frame.columns)},
                    )
                imported += 1
                print(f"OK {path.name} -> public.{target} ({len(frame)} rows, {len(frame.columns)} cols)")
            except Exception as error:
                failed += 1
                # Do not print connection strings, credentials or CSV values.
                report_import_error(path.name, error)
    except Exception as error:
        report_connection_error(error)
        return 1
    finally:
        if engine is not None:
            engine.dispose()

    print(f"Finished: {imported} imported, {skipped} skipped, {failed} failed.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
