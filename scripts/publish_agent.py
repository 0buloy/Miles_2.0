#!/usr/bin/env python3
"""Publish agent/agent.yaml to Foundry as a new agent version (000-platform T021, research R-07).

    FOUNDRY_PROJECT_ENDPOINT=... FOUNDRY_CHAT_DEPLOYMENT=... python scripts/publish_agent.py [--dry-run]

Builds a PromptAgentDefinition with the 8 function tools (strict-mode-safe
parameters; the full contracts stay in the service) and the response schema.
"""

from __future__ import annotations

import argparse
import json
import os
import string
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from miles_service.contracts import load_tool_contracts, strip_for_model, to_foundry_function  # noqa: E402


def build(agent_dir: Path) -> dict:
    spec = yaml.safe_load((agent_dir / "agent.yaml").read_text(encoding="utf-8"))
    model = string.Template(spec["model"]).substitute(os.environ)
    contracts = load_tool_contracts((agent_dir / spec["tools_dir"]).parent)
    unknown = set(spec["tools"]) - set(contracts)
    if unknown:
        raise SystemExit(f"agent.yaml lists unknown tools: {sorted(unknown)}")
    schema = json.loads((agent_dir / spec["response_format"]["schema_file"]).read_text(encoding="utf-8"))
    return {
        "name": spec["name"],
        "description": spec["description"].strip(),
        "model": model,
        "instructions": (agent_dir / spec["instructions_file"]).read_text(encoding="utf-8"),
        "temperature": spec.get("temperature"),
        "tools": [to_foundry_function(contracts[name]) for name in spec["tools"]],
        "response_format": {"name": spec["response_format"]["name"], "strict": spec["response_format"]["strict"],
                            "schema": strip_for_model(schema)},
        "metadata": {k: str(v) for k, v in (spec.get("metadata") or {}).items()},
    }


def publish(defn: dict) -> str:
    from azure.ai.projects import AIProjectClient
    from azure.ai.projects.models import (
        FunctionTool, PromptAgentDefinition, PromptAgentDefinitionTextOptions, TextResponseFormatJsonSchema,
    )
    from azure.identity import DefaultAzureCredential

    client = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())
    definition = PromptAgentDefinition(
        model=defn["model"],
        instructions=defn["instructions"],
        temperature=defn["temperature"],
        tools=[FunctionTool(**tool) for tool in defn["tools"]],
        text=PromptAgentDefinitionTextOptions(format=TextResponseFormatJsonSchema(**defn["response_format"])),
    )
    version = client.agents.create_version(
        defn["name"], definition=definition, description=defn["description"], metadata=defn["metadata"]
    )
    return f"{defn['name']} version {version.version}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="print the definition instead of publishing")
    args = parser.parse_args()
    if args.dry_run:
        os.environ.setdefault("FOUNDRY_CHAT_DEPLOYMENT", "<chat-deployment>")
    defn = build(ROOT / "agent")
    if args.dry_run:
        print(json.dumps({**defn, "instructions": f"<{len(defn['instructions'])} characters>"}, indent=2))
        return
    print("Published", publish(defn))


if __name__ == "__main__":
    main()
