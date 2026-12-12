import os, re, json, math, struct, threading
from decimal import Decimal
from datetime import date, datetime

import pyodbc
from azure.identity import InteractiveBrowserCredential
from dotenv import load_dotenv
from pydantic_ai import ModelRetry

load_dotenv(override=True)

TABLE = "dbo.ActualSales_NONS4HANA"
BANNED = r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|MERGE|TRUNCATE|EXEC|EXECUTE|GRANT|REVOKE|INTO)\b"

_credential = InteractiveBrowserCredential()
_lock = threading.Lock()


def get_conn():
    """Open a new connection. The credential caches the token until it nears expiry."""
    with _lock:  # prevents two simultaneous browser logins
        token = _credential.get_token("https://database.windows.net/.default").token

    token_bytes = token.encode("utf-16-le")
    token_struct = struct.pack(f"<I{len(token_bytes)}s", len(token_bytes), token_bytes)

    conn_str = (
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={os.getenv('FABRIC_SERVER')},1433;"
        f"DATABASE={os.getenv('FABRIC_DATABASE')};"
        "Encrypt=yes;TrustServerCertificate=no;"
    )
    SQL_COPT_SS_ACCESS_TOKEN = 1256
    return pyodbc.connect(conn_str, attrs_before={SQL_COPT_SS_ACCESS_TOKEN: token_struct})


def load_schema():
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT COLUMN_NAME, DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS "
            "WHERE TABLE_SCHEMA='dbo' AND TABLE_NAME='ActualSales_NONS4HANA' "
            "ORDER BY ORDINAL_POSITION"
        )
        return [(str(r[0]), str(r[1])) for r in cur.fetchall()]
    finally:
        conn.close()


SCHEMA_TEXT = "\n".join(f"- {n} ({t})" for n, t in load_schema())


def convert_value(v):
    if v is None or isinstance(v, (str, int, bool)):
        return v
    if isinstance(v, float):
        return v if math.isfinite(v) else None
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    return str(v)


def run_sql(sql: str) -> str:
    q = sql.strip().rstrip(";")
    if not q.upper().startswith("SELECT"):
        raise ModelRetry("Only SELECT queries are allowed.")
    if ";" in q:
        raise ModelRetry("Only one statement is allowed.")
    if re.search(r"--|/\*|\*/", q):
        raise ModelRetry("Remove SQL comments.")
    if re.search(BANNED, q, re.I):
        raise ModelRetry("Unsafe keyword. Use a plain SELECT.")
    if "actualsales_nons4hana" not in q.lower():
        raise ModelRetry(f"Query {TABLE} only.")

    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(q)
        cols = [str(d[0]) for d in cur.description]
        rows = cur.fetchmany(50)
        data = [{k: convert_value(v) for k, v in zip(cols, r)} for r in rows]
        return json.dumps(
            {"columns": cols, "rows": data, "truncated": len(rows) == 50},
            ensure_ascii=False,
        )
    except Exception as e:
        raise ModelRetry(f"SQL failed: {str(e)[:300]}. Fix the query and try again.")
    finally:
        conn.close()