"""Contracts are consistent with the code, and only propose_changes writes (CHK-03)."""

import ast
from pathlib import Path

from miles_service.contracts import strip_for_model, to_foundry_function
from miles_service.tools import ALL_TOOLS, ToolRegistry

SRC = Path(__file__).resolve().parents[1] / "src" / "miles_service"


def test_eight_tools_and_registry_matches(tool_contracts):
    assert set(tool_contracts) == ALL_TOOLS
    assert len(tool_contracts) <= 8                         # constraint in 000-platform/plan.md
    ToolRegistry(tool_contracts)                              # raises if contracts and executors differ


def test_only_propose_changes_writes(tool_contracts):
    writers = {name for name, c in tool_contracts.items() if c["x-miles"]["writes"]}
    assert writers == {"propose_changes"}


def test_every_contract_declares_injected_caller(tool_contracts):
    for contract in tool_contracts.values():
        injected = contract["x-miles"]["injected_context"]
        assert "caller.user_oid" in injected
        assert "caller" not in contract["parameters"]["properties"]   # the model can't pass a caller
        assert "user_oid" not in contract["parameters"]["properties"]


def test_tools_never_import_approvals():
    for path in (SRC / "tools").glob("*.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                names = {a.name for a in node.names}
                assert not (node.module or "").endswith("approvals") and "approvals" not in names, path.name


def test_strict_schema_for_model_has_no_unsupported_keywords(tool_contracts):
    for contract in tool_contracts.values():
        fn = to_foundry_function(contract)
        text = str(fn["parameters"])
        for keyword in ("'pattern'", "'maxLength'", "'minimum'", "'maxItems'"):
            assert keyword not in text
        assert fn["strict"] is True
    assert strip_for_model({"type": "string", "pattern": "x"}) == {"type": "string"}


def test_strict_mode_requires_every_property(tool_contracts):
    def check(schema, where):
        if isinstance(schema, dict):
            if schema.get("type") == "object" or (isinstance(schema.get("type"), list) and "object" in schema["type"]):
                if "properties" in schema:
                    assert set(schema["required"]) == set(schema["properties"]), where
                    assert schema.get("additionalProperties") is False, where
            for key, value in schema.items():
                check(value, f"{where}.{key}")
        elif isinstance(schema, list):
            for i, value in enumerate(schema):
                check(value, f"{where}[{i}]")

    for name, contract in tool_contracts.items():
        check(contract["parameters"], name)
