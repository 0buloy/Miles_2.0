#!/usr/bin/env python3
"""Publish agent/agent.yaml to Foundry as a new agent version (000-platform T021, research R-07).

    FOUNDRY_PROJECT_ENDPOINT=... FOUNDRY_CHAT_DEPLOYMENT=... python scripts/publish_agent.py [--dry-run]
    FOUNDRY_PROJECT_ENDPOINT=... FOUNDRY_FAST_DEPLOYMENT=... python scripts/publish_agent.py --fast

Builds a PromptAgentDefinition with the 8 function tools (strict-mode-safe
parameters; the full contracts stay in the service) and the response schema.
`--fast` publishes the same definition as `miles-fast` on the cheaper deployment, used
only for scheduled job turns, and only if that model passed the job datasets (R-04).
Set FOUNDRY_AGENT_VERSION (infra `agentVersion`) to the printed version to pin it.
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


def build(agent_dir: Path, fast: bool = False) -> dict:
    spec = yaml.safe_load((agent_dir / "agent.yaml").read_text(encoding="utf-8"))
    if fast:
        spec = {**spec, **spec["fast"]}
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
    from azure.identity import AzureCliCredential

    # The account from `az login`, not one that another tool on this computer is signed in with.
    client = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
                             credential=AzureCliCredential(process_timeout=60))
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
    parser.add_argument("--fast", action="store_true", help="publish miles-fast on FOUNDRY_FAST_DEPLOYMENT")
    args = parser.parse_args()
    if args.dry_run:
        os.environ.setdefault("FOUNDRY_CHAT_DEPLOYMENT", "<chat-deployment>")
        os.environ.setdefault("FOUNDRY_FAST_DEPLOYMENT", "<fast-deployment>")
    defn = build(ROOT / "agent", fast=args.fast)
    if args.dry_run:
        print(json.dumps({**defn, "instructions": f"<{len(defn['instructions'])} characters>"}, indent=2))
        return
    print("Published", publish(defn))


if __name__ == "__main__":
    main()
