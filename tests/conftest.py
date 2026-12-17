from __future__ import annotations

from pathlib import Path

import pytest

from miles_service.contracts import load_response_schema, load_tool_contracts
from miles_service.identity import Caller, Role

CONTRACTS = Path(__file__).resolve().parents[1] / "specs" / "000-platform" / "contracts"
TENANT = "11111111-1111-1111-1111-111111111111"


@pytest.fixture(scope="session")
def contracts_dir() -> Path:
    return CONTRACTS


@pytest.fixture(scope="session")
def tool_contracts():
    return load_tool_contracts(CONTRACTS)


@pytest.fixture(scope="session")
def response_schema():
    return load_response_schema(CONTRACTS)


def make_caller(roles: dict[str, Role] | None = None, name: str = "Dana", can_start: bool = False) -> Caller:
    return Caller(user_oid="aaaa", tenant_id=TENANT, display_name=name, project_roles=roles or {},
                  can_start_projects=can_start)


@pytest.fixture
def phoenix_pm() -> Caller:
    return make_caller({"phoenix": Role.PM})


@pytest.fixture
def phoenix_member() -> Caller:
    return make_caller({"phoenix": Role.MEMBER})
