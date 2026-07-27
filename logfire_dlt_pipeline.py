from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import dlt
from dotenv import load_dotenv
from logfire.experimental.query_client import LogfireQueryClient

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")


def _query_logfire(limit: int = 1000, lookback_days: int = 30) -> list[dict[str, Any]]:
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

    return result.get("rows", [])


@dlt.resource(name="logfire_records", write_disposition="replace")
def logfire_records(limit: int = 1000, lookback_days: int = 30):
    rows = _query_logfire(limit=limit, lookback_days=lookback_days)
    for row in rows:
        yield row


def run_pipeline(limit: int = 1000, lookback_days: int = 30) -> None:
    pipeline = dlt.pipeline(
        pipeline_name="logfire_pipeline",
        destination="duckdb",
        dataset_name="logfire",
        progress="log",
    )
    info = pipeline.run(
        logfire_records(limit=limit, lookback_days=lookback_days),
        table_name="logfire_records",
    )
    print(info)


if __name__ == "__main__":
    run_pipeline()
