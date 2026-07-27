from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import duckdb
from dotenv import load_dotenv
from logfire.experimental.query_client import LogfireQueryClient

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")


def _safe_identifier(name: str) -> str:
    return "".join(ch if ch.isalnum() or ch == "_" else "_" for ch in name)


def _sql_type_for(datatype: Any) -> str:
    if isinstance(datatype, dict):
        if "Timestamp" in datatype:
            return "TIMESTAMP"
        if "Int" in datatype:
            return "BIGINT"
        if "Float" in datatype:
            return "DOUBLE"
        if "Bool" in datatype:
            return "BOOLEAN"
        return "VARCHAR"

    if datatype in {"Utf8", "String", "LargeUtf8", "Binary", "LargeBinary"}:
        return "VARCHAR"
    if datatype in {"Int8", "Int16", "Int32", "Int64", "UInt8", "UInt16", "UInt32", "UInt64"}:
        return "BIGINT"
    if datatype in {"Float32", "Float64", "Decimal"}:
        return "DOUBLE"
    if datatype in {"Bool"}:
        return "BOOLEAN"
    return "VARCHAR"


def _normalize_value(value: Any, datatype: Any) -> Any:
    if value is None:
        return None
    if isinstance(datatype, dict) and "Timestamp" in datatype:
        if isinstance(value, str):
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        return value
    return value


def pull_logfire_to_duckdb(
    db_path: str | os.PathLike[str] | None = None,
    table_name: str = "logfire_records",
    lookback_days: int = 30,
    limit: int = 1000,
) -> Path:
    db_path = Path(db_path or ROOT / "logfire.duckdb")
    read_token = os.getenv("LOGFIRE_READ_TOKEN")
    if not read_token:
        raise RuntimeError("LOGFIRE_READ_TOKEN is not set")

    min_timestamp = datetime.now(timezone.utc) - timedelta(days=lookback_days)

    with LogfireQueryClient(read_token=read_token) as client:
        result = client.query_json_rows(
            sql="SELECT * FROM records",
            min_timestamp=min_timestamp,
            limit=limit,
        )

    columns = result.get("columns", [])
    rows = result.get("rows", [])

    if not columns:
        raise RuntimeError("No columns were returned from the Logfire query")

    column_names = [column["name"] for column in columns]
    column_defs = [
        f"{_safe_identifier(name)} {_sql_type_for(column.get('datatype'))}"
        for name, column in zip(column_names, columns)
    ]

    with duckdb.connect(str(db_path)) as conn:
        conn.execute(f"DROP TABLE IF EXISTS {_safe_identifier(table_name)}")
        conn.execute(
            f"CREATE TABLE {_safe_identifier(table_name)} ({', '.join(column_defs)})"
        )

        if rows:
            normalized_rows = [
                tuple(
                    _normalize_value(row.get(name), column.get("datatype"))
                    for name, column in zip(column_names, columns)
                )
                for row in rows
            ]
            placeholders = ", ".join(["?"] * len(column_names))
            insert_sql = (
                f"INSERT INTO {_safe_identifier(table_name)} "
                f"({', '.join(_safe_identifier(name) for name in column_names)}) "
                f"VALUES ({placeholders})"
            )
            conn.executemany(insert_sql, normalized_rows)

    return db_path


if __name__ == "__main__":
    db_path = pull_logfire_to_duckdb()
    print(f"Saved Logfire data to {db_path}")
    with duckdb.connect(str(db_path)) as conn:
        count = conn.execute(
            f"SELECT COUNT(*) FROM {_safe_identifier('logfire_records')}"
        ).fetchone()[0]
        print(f"Rows stored: {count}")
