"""scripts/setup_mailbox.ps1 against a pretend Exchange: only the intake mailbox, and only once ready."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "setup_mailbox.ps1"
PWSH = os.environ.get("PWSH") or shutil.which("pwsh")
TENANT, APP, OBJECT = (f"{n}" * 8 + f"-{n * 4}-{n * 4}-{n * 4}-{n * 12}" for n in "123")
MAILBOX = "miles-intake@contoso.com"
NOT_READY = ("||You must be assigned a delegating role assignment to the management role or its parent "
             "in the hierarchy without a scope restriction.")
NEW_SCOPE = f"New-ManagementScope Miles intake mailbox: PrimarySmtpAddress -eq '{MAILBOX}'"
NEW_ROLE = f"New-ManagementRoleAssignment {APP} Application Mail.ReadWrite in Miles intake mailbox"

EXCHANGE = r"""
$global:s = $env:EXCHANGE | ConvertFrom-Json; $global:refusals = @($s.refusals)
function global:Log($text) { Add-Content -Path $env:CALLS -Value $text }
function global:Start-Sleep { param($Seconds) Log "wait $Seconds" }
function global:Connect-ExchangeOnline { param([switch]$ShowBanner, [switch]$DisableWAM) }
function global:Disconnect-ExchangeOnline { param([switch]$Confirm) Log 'signed out' }
function global:Get-ConnectionInformation { [pscustomobject]@{ TenantID = $s.tenant } }
function global:Get-OrganizationConfig { [CmdletBinding()] param() [pscustomobject]@{ IsDehydrated = $s.new } }
function global:Enable-OrganizationCustomization { [CmdletBinding()] param() Log 'Enable-OrganizationCustomization' }
function global:Get-ServicePrincipal { [CmdletBinding()] param() if ($s.app) { [pscustomobject]@{ AppId = $s.app } } }
function global:New-ServicePrincipal { [CmdletBinding()] param($AppId, $ObjectId, $DisplayName) Log "New-ServicePrincipal $AppId $ObjectId $DisplayName" }
function global:Get-ManagementScope { [CmdletBinding()] param() if ($s.scope) { [pscustomobject]@{ Name = 'Miles intake mailbox'; RecipientFilter = $s.scope } } }
function global:New-ManagementScope { [CmdletBinding()] param($Name, $RecipientRestrictionFilter) Log "New-ManagementScope ${Name}: $RecipientRestrictionFilter" }
function global:Set-ManagementScope { [CmdletBinding()] param($Identity, $RecipientRestrictionFilter) Log "Set-ManagementScope ${Identity}: $RecipientRestrictionFilter" }
function global:New-ManagementRoleAssignment { [CmdletBinding()] param($App, $Role, $CustomResourceScope)
  Log "New-ManagementRoleAssignment $App $Role in $CustomResourceScope"
  if ($refusals.Count) { $no = $refusals[0]; $global:refusals = @($refusals | Select-Object -Skip 1); Write-Error $no } }
function global:Get-Mailbox { [CmdletBinding()] param($ResultSize) $s.mailboxes | ForEach-Object { [pscustomobject]@{ PrimarySmtpAddress = $_ } } }
function global:Test-ServicePrincipalAuthorization { [CmdletBinding()] param($Identity, $Resource)
  [pscustomobject]@{ RoleName = 'Application Mail.ReadWrite'; InScope = "$($s.reach -contains $Resource)" } }
try { & $env:SCRIPT -TenantId $env:TENANT -AppId $env:APP -ObjectId $env:OBJECT -Mailbox $env:MAILBOX -Tries 3 -WaitSeconds 7 }
catch { $_.Exception.Message; exit 1 }  # uncaught, PowerShell would wrap the text to the screen
"""


@pytest.fixture
def run(tmp_path):
    if not PWSH:
        pytest.skip("needs PowerShell 7 (pwsh)")

    def _run(**exchange):
        state = {"tenant": TENANT, "new": False, "app": None, "scope": None, "refusals": [],
                 "mailboxes": ["someone@contoso.com", MAILBOX], "reach": [MAILBOX], **exchange}
        calls = tmp_path / "calls.txt"
        calls.write_text("", encoding="utf-8")
        runner = tmp_path / "run.ps1"
        runner.write_text(EXCHANGE, encoding="utf-8")
        env = {**os.environ, "EXCHANGE": json.dumps(state), "CALLS": str(calls), "SCRIPT": str(SCRIPT), "TENANT": TENANT,
               "APP": APP, "OBJECT": OBJECT, "MAILBOX": MAILBOX, "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": "1", "NO_COLOR": "1"}
        result = subprocess.run([PWSH, "-NoProfile", "-NonInteractive", "-File", str(runner)], env=env,
                                capture_output=True, text=True, timeout=120)
        return result, calls.read_text(encoding="utf-8").splitlines()

    return _run


def test_a_new_tenant_is_set_up_and_a_slow_exchange_is_waited_for(run):
    result, calls = run(new=True, refusals=[NOT_READY, NOT_READY])
    assert result.returncode == 0, result.stdout + result.stderr
    assert calls == ["Enable-OrganizationCustomization", f"New-ServicePrincipal {APP} {OBJECT} Miles", NEW_SCOPE,
                     NEW_ROLE, "wait 7", NEW_ROLE, "wait 7", NEW_ROLE, "signed out"]
    assert "Miles can't reach another mailbox" in result.stdout and "Done." in result.stdout


def test_a_second_run_changes_nothing(run):
    result, calls = run(app=APP, scope=f"PrimarySmtpAddress -eq '{MAILBOX}'", refusals=["||The assignment already exists."])
    assert result.returncode == 0, result.stdout + result.stderr
    assert calls == [NEW_ROLE, "signed out"]


def test_another_mailbox_moves_the_limit(run):
    _, calls = run(app=APP, scope="PrimarySmtpAddress -eq 'old@contoso.com'")
    assert calls[0] == f"Set-ManagementScope Miles intake mailbox: PrimarySmtpAddress -eq '{MAILBOX}'"


@pytest.mark.parametrize(("exchange", "message", "changes"), [
    ({"tenant": "another-tenant"}, "Nothing was changed", []),
    ({"app": APP, "scope": f"PrimarySmtpAddress -eq '{MAILBOX}'", "refusals": ["||The role wasn't found."]}, "wasn't found", [NEW_ROLE]),
    ({"app": APP, "scope": f"PrimarySmtpAddress -eq '{MAILBOX}'", "refusals": [NOT_READY] * 3}, "delegating role",
     [NEW_ROLE, "wait 7", NEW_ROLE, "wait 7", NEW_ROLE]),
    ({"app": APP, "scope": f"PrimarySmtpAddress -eq '{MAILBOX}'", "reach": []}, "can't reach", [NEW_ROLE]),
    ({"app": APP, "scope": f"PrimarySmtpAddress -eq '{MAILBOX}'", "reach": [MAILBOX, "someone@contoso.com"]},
     "can also reach another mailbox", [NEW_ROLE]),
])
def test_it_stops_and_says_why(run, exchange, message, changes):
    result, calls = run(**exchange)
    assert result.returncode != 0 and calls == [*changes, "signed out"]
    assert message in " ".join((result.stdout + result.stderr).split()) and "Done." not in result.stdout
