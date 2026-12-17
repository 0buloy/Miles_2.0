#!/usr/bin/env python3
"""Apply a T-SQL file (split on GO) to Azure SQL with Entra authentication (quickstart §4).

    MILES_SQL_SERVER=... MILES_SQL_DATABASE=... python scripts/db_apply.py db/schema.sql
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path


def batches(sql: str) -> list[str]:
    return [b.strip() for b in re.split(r"^\s*GO\s*;?\s*$", sql, flags=re.MULTILINE | re.IGNORECASE) if b.strip()]


def main(path: str) -> None:
    import mssql_python  # research R-14; fall back to pyodbc + ODBC Driver 18 if needed

    conn = mssql_python.connect(
        f"Server=tcp:{os.environ['MILES_SQL_SERVER']},1433;Database={os.environ['MILES_SQL_DATABASE']};"
        "Encrypt=yes;Authentication=ActiveDirectoryDefault"
    )
    cursor = conn.cursor()
    for i, batch in enumerate(batches(Path(path).read_text(encoding="utf-8")), 1):
        cursor.execute(batch)
        print(f"batch {i} ok")
    conn.commit()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
