#!/usr/bin/env python3
"""Set up the Azure SQL database with Entra authentication (quickstart §4).

    export MILES_SQL_SERVER=<server>.database.windows.net MILES_SQL_DATABASE=miles
    python scripts/db_apply.py db/schema.sql        # run a T-SQL file, split on GO
    python scripts/db_apply.py --grant <web app>    # the web app's identity may read and write

Sign in first with `az login --tenant <Azure tenant ID>`, as a member of the SQL admin
group. The deploy prints these commands with the values filled in. At first the database's
firewall lets in only Azure: if it refuses this computer, this prints the command that lets
it in (with the resource group filled in when MILES_RESOURCE_GROUP is set).
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path
from typing import Any

# A managed identity's user is its name: for the web app's own identity, the web app's name.
IDENTITY_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,59}$")
REFUSED_IP = re.compile(r"Client with IP address '([0-9A-Fa-f.:]+)' is not allowed")
FIREWALL_RULE = "deploy-computer"


def batches(sql: str) -> list[str]:
    return [b.strip() for b in re.split(r"^\s*GO\s*;?\s*$", sql, flags=re.MULTILINE | re.IGNORECASE) if b.strip()]


def grant_statements(identity: str) -> list[str]:
    """db_datareader + db_datawriter for a managed identity, by name. Safe to run again."""
    if not IDENTITY_NAME.match(identity or ""):
        raise ValueError(f"not a managed identity name: {identity!r} (use the web app's name)")
    user = f"[{identity}]"
    return [
        f"IF DATABASE_PRINCIPAL_ID(N'{identity}') IS NULL CREATE USER {user} FROM EXTERNAL PROVIDER;",
        f"ALTER ROLE db_datareader ADD MEMBER {user};",
        f"ALTER ROLE db_datawriter ADD MEMBER {user};",
    ]


def firewall_help(error: Exception, server: str, resource_group: str = "") -> str | None:
    """The commands that let this computer in and out again, if the firewall refused it."""
    found = REFUSED_IP.search(str(error))
    if not found:
        return None
    ip, name, group = found.group(1), server.split(".", 1)[0], resource_group or "<resource group>"
    return (
        f"The database's firewall refused this computer ({ip}). Let it in, wait a few minutes, "
        "and run this again:\n"
        f"  az sql server firewall-rule create --resource-group {group} --server {name} "
        f"--name {FIREWALL_RULE} --start-ip-address {ip} --end-ip-address {ip}\n"
        "When you're done, close it again:\n"
        f"  az sql server firewall-rule delete --resource-group {group} --server {name} --name {FIREWALL_RULE}"
    )


def connect(server: str, database: str) -> Any:
    import mssql_python  # research R-14; fall back to pyodbc + ODBC Driver 18 if needed
    from azure.identity import AzureCliCredential

    return mssql_python.connect(
        f"Server=tcp:{server},1433;Database={database};Encrypt=yes",
        # The account from `az login`, not one that another tool on this computer is signed in with.
        token_provider=AzureCliCredential(process_timeout=60),
        # Unused for an hour, the database pauses. It then refuses connections for about a
        # minute while it wakes up (error 40613), so keep trying for a minute and a half.
        retry_policy=mssql_python.RetryPolicy(max_attempts=10, backoff="fixed", base_delay=10, jitter=False),
    )


def main(argv: list[str] | None = None, env: dict[str, str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sql_file", nargs="?", type=Path, help="T-SQL file to run, split on GO")
    parser.add_argument("--grant", metavar="IDENTITY", help="let this managed identity (the web app's name) read and write")
    args = parser.parse_args(argv)
    env = os.environ if env is None else env
    if not args.sql_file and not args.grant:
        parser.error("give a T-SQL file, --grant, or both")
    server, database = env.get("MILES_SQL_SERVER", ""), env.get("MILES_SQL_DATABASE", "")
    if not server or not database:
        parser.error("set MILES_SQL_SERVER and MILES_SQL_DATABASE (the deploy prints both)")
    statements = batches(args.sql_file.read_text(encoding="utf-8")) if args.sql_file else []
    if args.grant:
        try:
            statements += grant_statements(args.grant)
        except ValueError as error:
            parser.error(str(error))
    print("Connecting (if the database is asleep, waking it takes about a minute) ...", flush=True)
    try:
        conn = connect(server, database)
    except Exception as error:  # the driver's error classes differ between versions
        message = firewall_help(error, server, env.get("MILES_RESOURCE_GROUP", ""))
        if message is None:
            raise
        print(message, file=sys.stderr)
        return 2
    cursor = conn.cursor()
    for i, statement in enumerate(statements, 1):
        cursor.execute(statement)
        print(f"batch {i} ok")
    conn.commit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
