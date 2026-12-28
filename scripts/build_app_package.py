#!/usr/bin/env python3
"""Fill the ${{...}} placeholders in appPackage/manifest.json and zip the Teams app (T003)."""

from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "appPackage"


def render(template: str, values: dict[str, str]) -> str:
    def sub(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in values:
            raise SystemExit(f"no value for placeholder {name}")
        return values[name]

    return re.sub(r"\$\{\{(\w+)\}\}", sub, template)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bot-id", required=True)
    parser.add_argument("--teams-app-id", help="default: the bot ID, so every build is the same Teams app")
    parser.add_argument("--hostname", required=True, help="web app host name, without https://")
    parser.add_argument("--out", type=Path, default=PACKAGE / "build" / "miles.zip")
    args = parser.parse_args()

    manifest = render(
        (PACKAGE / "manifest.json").read_text(encoding="utf-8"),
        {"TEAMS_APP_ID": args.teams_app_id or args.bot_id, "BOT_ID": args.bot_id, "MILES_HOSTNAME": args.hostname},
    )
    json.loads(manifest)  # still valid JSON after substitution
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", manifest)
        for icon in ("color.png", "outline.png"):
            zf.write(PACKAGE / icon, icon)
    print(args.out)


if __name__ == "__main__":
    main()
