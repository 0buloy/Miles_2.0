<#
.SYNOPSIS
Lets Miles read and write one mailbox, the intake mailbox, and no other (quickstart, section 3.2; research R-03).

.DESCRIPTION
Run it after the admin consent. A browser opens: sign in as a Global Administrator or Exchange
Administrator of the Microsoft 365 tenant. It changes only what is missing, so it can run again.
Needs PowerShell 7 and the ExchangeOnlineManagement module (3.7.2 or later).

.EXAMPLE
pwsh scripts/setup_mailbox.ps1 -TenantId <Microsoft 365 tenant ID> -AppId <botAppId> -ObjectId <Object ID of "Miles" in Enterprise applications> -Mailbox miles-intake@contoso.com
#>
param(
    [Parameter(Mandatory)] [guid] $TenantId,
    [Parameter(Mandatory)] [guid] $AppId,
    [Parameter(Mandatory)] [guid] $ObjectId,
    [Parameter(Mandatory)] [string] $Mailbox,
    [string] $Name = 'Miles',
    [int] $Tries = 30,
    [int] $WaitSeconds = 120
)

$role = 'Application Mail.ReadWrite'
$scope = "$Name intake mailbox"
$filter = "PrimarySmtpAddress -eq '$Mailbox'"

# After a tenant's first custom setting, Exchange can refuse the next steps for a while, even to a
# Global Administrator. So wait and try again, but only for those two answers.
function Invoke-WhenReady([scriptblock] $Command) {
    for ($try = 1; ; $try++) {
        try { & $Command | Out-Null; return }
        catch {
            $message = $_.Exception.Message
            if ($message -match 'already exists') { return }
            if ($message -notmatch 'delegating role assignment|currently allowed in your organization' -or $try -ge $Tries) { throw }
            Write-Host "$(Get-Date -Format HH:mm:ss) Exchange isn't ready yet (try $try of $Tries). Trying again in $WaitSeconds seconds; leave this window open."
            Start-Sleep -Seconds $WaitSeconds
        }
    }
}

function Test-Reach([string] $Address) {
    $found = Test-ServicePrincipalAuthorization -Identity "$AppId" -Resource $Address -ErrorAction Stop | Where-Object RoleName -eq $role
    [bool]($found | Where-Object { "$($_.InScope)" -eq 'True' })
}

Write-Host 'Sign in in the browser with an admin account of the Microsoft 365 tenant ...'
Connect-ExchangeOnline -ShowBanner:$false -DisableWAM -ErrorAction Stop
try {
    $connected = (Get-ConnectionInformation | Select-Object -First 1).TenantID
    if ("$connected" -ne "$TenantId") { throw "You signed in to tenant $connected, not $TenantId. Nothing was changed." }

    if ((Get-OrganizationConfig -ErrorAction Stop).IsDehydrated) {
        Write-Host 'Turning on custom Exchange settings for this tenant (a one-time step).'
        Enable-OrganizationCustomization -ErrorAction Stop
    }

    if (-not (Get-ServicePrincipal -ErrorAction Stop | Where-Object AppId -eq "$AppId")) {
        New-ServicePrincipal -AppId "$AppId" -ObjectId "$ObjectId" -DisplayName $Name -ErrorAction Stop | Out-Null
    }
    Write-Host "Exchange knows the app $Name."

    $existing = Get-ManagementScope -ErrorAction Stop | Where-Object Name -eq $scope
    if (-not $existing) {
        Invoke-WhenReady { New-ManagementScope -Name $scope -RecipientRestrictionFilter $filter -ErrorAction Stop }
    } elseif ($existing.RecipientFilter -ne $filter) {
        Set-ManagementScope -Identity $scope -RecipientRestrictionFilter $filter -ErrorAction Stop
    }
    Write-Host "The limit '$scope' holds $Mailbox only."

    Invoke-WhenReady { New-ManagementRoleAssignment -App "$AppId" -Role $role -CustomResourceScope $scope -ErrorAction Stop }

    if (-not (Test-Reach $Mailbox)) { throw "Exchange says $Name can't reach $Mailbox. Does the mailbox exist?" }
    Write-Host "$Name can read and write $Mailbox."
    $other = Get-Mailbox -ResultSize 5 -WarningAction SilentlyContinue | Where-Object PrimarySmtpAddress -ne $Mailbox | Select-Object -First 1
    if ($other -and (Test-Reach "$($other.PrimarySmtpAddress)")) { throw "$Name can also reach another mailbox. Look at Get-ManagementRoleAssignment -Role '$role'." }
    if ($other) { Write-Host "$Name can't reach another mailbox (checked one)." }
    Write-Host 'Done. It can take up to 2 hours before Miles can use it.'
} finally {
    Disconnect-ExchangeOnline -Confirm:$false -ErrorAction SilentlyContinue | Out-Null
}
