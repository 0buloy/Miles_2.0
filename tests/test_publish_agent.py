"""scripts/publish_agent.py sends Foundry the agent definition it accepts (T021, research R-07)."""

import importlib.util
import json
from pathlib import Path

import azure.ai.projects
import azure.identity
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("publish_agent", ROOT / "scripts" / "publish_agent.py")
publish_agent = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(publish_agent)

# Keywords OpenAI's strict mode refuses in a schema.
REFUSED = {"minLength", "maxLength", "pattern", "format", "minimum", "maximum", "multipleOf", "minItems", "maxItems",
           "uniqueItems", "oneOf", "allOf", "not", "if", "then", "else", "default", "examples", "$schema", "$id"}


@pytest.fixture
def published(monkeypatch):
    """Runs the publish step without Azure; returns what it printed and the call it made."""
    made = {}

    class Agents:
        def create_version(self, name, **body):
            made.update(body, name=name)
            return type("Version", (), {"version": "7"})()

    def client(endpoint, credential):
        made.update(endpoint=endpoint, credential=type(credential).__name__)
        return type("Client", (), {"agents": Agents()})()

    monkeypatch.setattr(azure.ai.projects, "AIProjectClient", client)
    monkeypatch.setenv("FOUNDRY_PROJECT_ENDPOINT", "https://miles.services.ai.azure.com/api/projects/miles")
    monkeypatch.setenv("FOUNDRY_CHAT_DEPLOYMENT", "chat")
    printed = publish_agent.publish(publish_agent.build(ROOT / "agent"))
    return printed, made


def test_it_publishes_a_new_version_of_miles_with_the_az_account(published):
    printed, made = published
    assert printed == "miles version 7" and made["name"] == "miles"
    assert made["credential"] == "AzureCliCredential"
    assert made["definition"]["kind"] == "prompt" and made["definition"]["model"] == "chat"


def test_every_schema_follows_the_strict_rules(published):
    definition = json.loads(json.dumps(published[1]["definition"].as_dict()))
    schemas = {tool["name"]: tool["parameters"] for tool in definition["tools"]}
    assert len(schemas) == 8 and all(tool["strict"] for tool in definition["tools"])
    schemas["answer"] = definition["text"]["format"]["schema"]

    def problems(node, path, is_name=False):
        if isinstance(node, list):
            return [p for i, item in enumerate(node) for p in problems(item, f"{path}/{i}")]
        if not isinstance(node, dict):
            return []
        found = [] if is_name else [f"{path}: {word}" for word in REFUSED & set(node)]
        if not is_name and "properties" in node:
            if node.get("additionalProperties") is not False or set(node.get("required", [])) != set(node["properties"]):
                found.append(f"{path}: every property must be required, and no others allowed")
        return found + [p for key, value in node.items()
                        for p in problems(value, f"{path}/{key}", is_name=key == "properties" and not is_name)]

    assert [p for name, schema in schemas.items() for p in problems(schema, name)] == []
