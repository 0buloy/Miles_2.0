"""Tool contracts: one JSON file per tool in specs/000-platform/contracts/tools/.

The full contract (with `returns` and `x-miles`) stays in the service and is
used to validate every tool call in code. Foundry receives only name,
description, a strict-mode-safe copy of `parameters`, and `strict`.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

# Keywords that strict function calling may reject. They are still enforced
# in code by validate_arguments() against the full contract.
_STRIP_FOR_MODEL = {"pattern", "minLength", "maxLength", "minimum", "maximum", "minItems", "maxItems", "format", "$schema", "$id"}


def load_tool_contracts(contracts_dir: Path) -> dict[str, dict[str, Any]]:
    tools = {}
    for path in sorted((contracts_dir / "tools").glob("*.json")):
        contract = json.loads(path.read_text(encoding="utf-8"))
        if contract["name"] != path.stem:
            raise ValueError(f"{path.name}: name {contract['name']!r} must match the file name")
        tools[contract["name"]] = contract
    return tools


def load_response_schema(contracts_dir: Path) -> dict[str, Any]:
    return json.loads((contracts_dir / "response.schema.json").read_text(encoding="utf-8"))


def strip_for_model(schema: Any) -> Any:
    if isinstance(schema, dict):
        return {k: strip_for_model(v) for k, v in schema.items() if k not in _STRIP_FOR_MODEL}
    if isinstance(schema, list):
        return [strip_for_model(v) for v in schema]
    return schema


def to_foundry_function(contract: dict[str, Any]) -> dict[str, Any]:
    """Dict accepted by azure.ai.projects.models.FunctionTool(**...)."""
    return {
        "name": contract["name"],
        "description": contract["description"],
        "parameters": strip_for_model(copy.deepcopy(contract["parameters"])),
        "strict": bool(contract.get("strict", True)),
    }


class ArgumentError(ValueError):
    code = "validation_error"


def validate_arguments(contract: dict[str, Any], arguments: dict[str, Any]) -> None:
    """Validate against the full contract (with patterns and limits)."""
    try:
        import jsonschema
    except ImportError as exc:  # pragma: no cover - jsonschema is a runtime dependency
        raise RuntimeError("jsonschema is required to validate tool arguments") from exc
    try:
        jsonschema.validate(arguments, contract["parameters"])
    except jsonschema.ValidationError as exc:
        raise ArgumentError(f"{contract['name']}: {exc.message}") from exc
