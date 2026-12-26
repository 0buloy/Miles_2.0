"""scripts/db_apply.py: the database steps of quickstart §4 (schema, grant, firewall help)."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("db_apply", ROOT / "scripts" / "db_apply.py")
db_apply = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(db_apply)

ENV = {
    "MILES_SQL_SERVER": "miles-abc-sql.database.windows.net",
    "MILES_SQL_DATABASE": "miles",
    "MILES_RESOURCE_GROUP": "rg-miles",
}
# What Azure SQL answers a computer its firewall doesn't let in (error 40615).
REFUSED = (
    "Cannot open server 'miles-abc-sql' requested by the login. Client with IP address '203.0.113.7' "
    "is not allowed to access the server. To enable access, use the Azure Management Portal or run "
    "sp_set_firewall_rule on the master database to create a firewall rule for this IP address or range."
)


class FakeConnection:
    def __init__(self):
        self.executed: list[str] = []
        self.committed = False

    def cursor(self):
        return self

    def execute(self, sql):
        self.executed.append(sql)

    def commit(self):
        self.committed = True


def test_the_grant_gives_the_web_app_read_and_write_and_is_safe_to_run_again():
    assert db_apply.grant_statements("miles-abc-app") == [
        "IF DATABASE_PRINCIPAL_ID(N'miles-abc-app') IS NULL CREATE USER [miles-abc-app] FROM EXTERNAL PROVIDER;",
        "ALTER ROLE db_datareader ADD MEMBER [miles-abc-app];",
        "ALTER ROLE db_datawriter ADD MEMBER [miles-abc-app];",
    ]


@pytest.mark.parametrize("name", ["", "x]; DROP TABLE project; --", "o'brien", "two words", "-dash-first", "a" * 61])
def test_the_grant_takes_only_an_identity_name(name):
    with pytest.raises(ValueError):
        db_apply.grant_statements(name)


def test_runs_the_schema_then_the_grant_in_one_transaction(tmp_path, monkeypatch):
    schema = tmp_path / "schema.sql"
    schema.write_text("CREATE TABLE a (id int);\nGO\nCREATE TABLE b (id int);\n", encoding="utf-8")
    conn = FakeConnection()
    monkeypatch.setattr(db_apply, "connect", lambda server, database: conn)
    assert db_apply.main([str(schema), "--grant", "miles-abc-app"], env=ENV) == 0
    assert conn.executed[:2] == ["CREATE TABLE a (id int);", "CREATE TABLE b (id int);"]
    assert conn.executed[2:] == db_apply.grant_statements("miles-abc-app") and conn.committed


def test_a_firewall_refusal_prints_the_commands_that_open_and_close_it(monkeypatch, capsys):
    def refuse(server, database):
        raise RuntimeError(REFUSED)

    monkeypatch.setattr(db_apply, "connect", refuse)
    assert db_apply.main(["--grant", "miles-abc-app"], env=ENV) == 2
    err = capsys.readouterr().err
    assert ("az sql server firewall-rule create --resource-group rg-miles --server miles-abc-sql "
            "--name deploy-computer --start-ip-address 203.0.113.7 --end-ip-address 203.0.113.7") in err
    assert "az sql server firewall-rule delete --resource-group rg-miles --server miles-abc-sql --name deploy-computer" in err


def test_other_connection_errors_are_not_hidden(monkeypatch):
    def fail(server, database):
        raise RuntimeError("Login failed for user '<token-identified principal>'.")

    monkeypatch.setattr(db_apply, "connect", fail)
    with pytest.raises(RuntimeError, match="Login failed"):
        db_apply.main(["--grant", "miles-abc-app"], env=ENV)


def test_says_what_is_missing(capsys):
    with pytest.raises(SystemExit):
        db_apply.main(["--grant", "miles-abc-app"], env={})
    assert "MILES_SQL_SERVER" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        db_apply.main([], env=ENV)


def test_the_schema_splits_into_batches():
    batches = db_apply.batches((ROOT / "db" / "schema.sql").read_text(encoding="utf-8"))
    assert batches and not any(b.upper() == "GO" for b in batches)
