"""Response contract and Adaptive Cards (FR-PLT-010, Constitution V).

Templates live in specs/000-platform/contracts/cards/. This module includes a
small expander for the subset of Adaptive Card templating the templates use:
`${path}`, `$data` (repeat over a list or rescope to an object), and `$when`
with `count(x) > 0`, `x > 0`, `x == 'text'`, joined by `||`.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

_EXPR = re.compile(r"\$\{([^}]*)\}")
_SKIP = object()

SAFE_FALLBACK: dict[str, Any] = {
    "answer": "Sorry, I couldn't produce a reliable answer this time. Nothing was proposed or changed. Please try again.",
    "confidence": "none",
    "sources": [],
    "gaps": [{"kind": "low_confidence", "detail": "The agent's answer did not pass validation."}],
    "next_step": "none",
    "proposal_code": None,
}


class AnswerInvalid(ValueError):
    pass


def validate_answer(raw: str | dict[str, Any], schema: dict[str, Any]) -> dict[str, Any]:
    """Parse and validate the agent's final output against response.schema.json (CHK-12)."""
    try:
        answer = json.loads(raw) if isinstance(raw, str) else raw
    except json.JSONDecodeError as exc:
        raise AnswerInvalid(f"not valid JSON: {exc.msg}") from exc
    import jsonschema

    try:
        jsonschema.validate(answer, schema)
    except jsonschema.ValidationError as exc:
        raise AnswerInvalid(exc.message) from exc
    return answer


def merge_gaps(answer: dict[str, Any], extra: list[dict[str, str]]) -> dict[str, Any]:
    """Add code-detected gaps (e.g. ignored instructions) the model left out."""
    kinds_details = {(g["kind"], g["detail"]) for g in answer["gaps"]}
    have_kinds = {g["kind"] for g in answer["gaps"]}
    for gap in extra:
        if gap["kind"] not in have_kinds and (gap["kind"], gap["detail"]) not in kinds_details:
            answer["gaps"].append(gap)
    return answer


# --- template expansion -------------------------------------------------------

def _lookup(path: str, scope: Any, root: Any) -> Any:
    """Resolve a dotted path in the current scope, falling back to the root data."""
    path = path.strip()
    if path.startswith("$root."):
        value, parts = root, path[len("$root."):].split(".")
    else:
        parts = path.split(".")
        value = scope if isinstance(scope, dict) and parts[0] in scope else root
    for part in parts:
        if not (isinstance(value, dict) and part in value):
            return None
        value = value[part]
    return value


def _when(expr: str, scope: Any, root: Any) -> bool:
    for part in expr.split("||"):
        part = part.strip()
        if m := re.fullmatch(r"count\(([\w.$]+)\)\s*>\s*0", part):
            if len(_lookup(m.group(1), scope, root) or []) > 0:
                return True
        elif m := re.fullmatch(r"([\w.$]+)\s*>\s*0", part):
            if (_lookup(m.group(1), scope, root) or 0) > 0:
                return True
        elif m := re.fullmatch(r"([\w.$]+)\s*==\s*'([^']*)'", part):
            if _lookup(m.group(1), scope, root) == m.group(2):
                return True
        else:
            raise ValueError(f"Unsupported $when expression: {part!r}")
    return False


def _render(node: Any, scope: Any, root: Any) -> Any:
    if isinstance(node, dict):
        if "$data" in node:
            data = _lookup(_EXPR.fullmatch(node["$data"]).group(1), scope, root)
            rest = {k: v for k, v in node.items() if k != "$data"}
            if isinstance(data, list):
                return [r for item in data if (r := _render(rest, item, root)) is not _SKIP]
            return _render(rest, data if data is not None else {}, root)
        if "$when" in node and not _when(_EXPR.fullmatch(node["$when"]).group(1), scope, root):
            return _SKIP
        out = {}
        for key, value in node.items():
            if key == "$when":
                continue
            rendered = _render(value, scope, root)
            if rendered is not _SKIP:
                out[key] = rendered
        return out
    if isinstance(node, list):
        out_list = []
        for item in node:
            rendered = _render(item, scope, root)
            if rendered is _SKIP:
                continue
            if isinstance(item, dict) and "$data" in item and isinstance(rendered, list):
                out_list.extend(rendered)
            else:
                out_list.append(rendered)
        return out_list
    if isinstance(node, str):
        whole = _EXPR.fullmatch(node)
        if whole:
            value = _lookup(whole.group(1), scope, root)
            return "" if value is None else value
        return _EXPR.sub(lambda m: "" if (v := _lookup(m.group(1), scope, root)) is None else str(v), node)
    return node


def render(template: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
    return _render(copy.deepcopy(template), data, data)


def load_template(contracts_dir: Path, name: str) -> dict[str, Any]:
    return json.loads((contracts_dir / "cards" / f"{name}.json").read_text(encoding="utf-8"))


def answer_card(contracts_dir: Path, answer: dict[str, Any], project_name: str) -> dict[str, Any]:
    data = dict(answer)
    data["project_name"] = project_name
    data["sources"] = [dict(s, link_text=f"[{s['title']}]({s['uri']})" if s.get("uri") else s["title"]) for s in answer["sources"]]
    return render(load_template(contracts_dir, "answer"), data)
