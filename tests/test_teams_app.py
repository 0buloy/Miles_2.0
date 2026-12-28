"""The Teams app package, and scripts/upload_teams_app.ps1 against a pretend Teams (quickstart §3.5)."""

import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PWSH = os.environ.get("PWSH") or shutil.which("pwsh")
BOT, TENANT, CATALOG_ID = (f"{n * 8}-{n * 4}-{n * 4}-{n * 4}-{n * 12}" for n in "123")
LINK = f"https://teams.microsoft.com/l/app/{CATALOG_ID}?tenantId={TENANT}"

TEAMS = r"""
$global:s = $env:TEAMS | ConvertFrom-Json
function global:Log($text) { Add-Content -Path $env:CALLS -Value $text }
function global:Start-Sleep { param($Seconds) Log "wait $Seconds" }
function global:Connect-MicrosoftTeams { [CmdletBinding()] param($TenantId, [switch]$DisableWAM) [pscustomobject]@{ TenantId = $s.tenant } }
function global:Disconnect-MicrosoftTeams { [CmdletBinding()] param() Log 'signed out' }
function global:Get-TeamsApp { [CmdletBinding()] param($ExternalId)
  if ($ExternalId -ne $env:BOT -or -not $s.has) { return }
  if ($s.slow -gt 0) { $s.slow--; return }
  [pscustomobject]@{ Id = $env:CATALOG_ID; DisplayName = 'Miles'; DistributionMethod = 'organization' } }
function global:New-TeamsApp { [CmdletBinding()] param($DistributionMethod, $Path)
  Log "New-TeamsApp $DistributionMethod"; if ($s.refuses) { Write-Error $s.refuses } else { $s.has = $true } }
function global:Set-TeamsApp { [CmdletBinding()] param($Id, $Path) Log "Set-TeamsApp $Id"; if ($s.refuses) { Write-Error $s.refuses } }
try { & $env:SCRIPT -TenantId $env:TENANT -Package $env:PACKAGE }
catch { $_.Exception.Message; exit 1 }  # uncaught, PowerShell would wrap the text to the screen
"""


@pytest.fixture
def package(tmp_path):
    out = tmp_path / "miles.zip"
    subprocess.run([sys.executable, str(ROOT / "scripts" / "build_app_package.py"), "--bot-id", BOT,
                    "--hostname", "miles.example", "--out", str(out)], check=True, capture_output=True)
    return out


def test_the_package_is_filled_in_and_keeps_one_app_id(package):
    """The Teams app ID is the bot's, so a later package updates the app instead of adding a second one."""
    with zipfile.ZipFile(package) as opened:
        text = opened.read("manifest.json").decode("utf-8")
        assert set(opened.namelist()) == {"manifest.json", "color.png", "outline.png"} and "${{" not in text
    manifest = json.loads(text)
    assert manifest["id"] == manifest["bots"][0]["botId"] == BOT and manifest["validDomains"] == ["miles.example"]


@pytest.mark.parametrize(("teams", "code", "changes", "says"), [
    ({}, 0, ["New-TeamsApp organization", "wait 5"], LINK),
    ({"slow": 2}, 0, ["New-TeamsApp organization", "wait 5", "wait 5", "wait 5"], LINK),
    ({"has": True}, 0, [f"Set-TeamsApp {CATALOG_ID}"], LINK),
    ({"tenant": BOT}, 1, [], "Nothing was changed"),
    ({"refuses": "Forbidden"}, 1, ["New-TeamsApp organization"], "Forbidden"),
    ({"has": True, "refuses": "Conflict"}, 1, [f"Set-TeamsApp {CATALOG_ID}"], "raise 'version' in appPackage/manifest.json"),
    ({"slow": 99}, 1, ["New-TeamsApp organization"] + ["wait 5"] * 12, "Built for your org"),
], ids=["new", "slow-to-list", "update", "wrong-tenant", "refused", "same-version", "never-listed"])
def test_uploading(package, tmp_path, teams, code, changes, says):
    if not PWSH:
        pytest.skip("needs PowerShell 7 (pwsh)")
    calls, runner = tmp_path / "calls.txt", tmp_path / "run.ps1"
    calls.write_text("", encoding="utf-8")
    runner.write_text(TEAMS, encoding="utf-8")
    env = {**os.environ, "TEAMS": json.dumps({"tenant": TENANT, "has": False, "slow": 0, "refuses": "", **teams}),
           "CALLS": str(calls), "SCRIPT": str(ROOT / "scripts" / "upload_teams_app.ps1"), "TENANT": TENANT, "BOT": BOT,
           "CATALOG_ID": CATALOG_ID, "PACKAGE": str(package), "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1", "NO_COLOR": "1"}
    result = subprocess.run([PWSH, "-NoProfile", "-NonInteractive", "-File", str(runner)], env=env,
                            capture_output=True, text=True, timeout=120)
    said = " ".join((result.stdout + result.stderr).split())
    assert (result.returncode, calls.read_text(encoding="utf-8").splitlines()) == (code, [*changes, "signed out"]), said
    assert says in said and ("Done." in said) is (code == 0)
