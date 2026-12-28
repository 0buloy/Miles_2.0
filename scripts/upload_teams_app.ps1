<#
.SYNOPSIS
Adds Miles to the Microsoft 365 tenant's own Teams apps, or updates it there (quickstart, section 3.5).

.DESCRIPTION
A browser opens: sign in as a Teams Administrator or Global Administrator of the Microsoft 365
tenant. At the end it prints the link that opens Miles in Teams, where people click Add.
Build the package first, with scripts/build_app_package.py. Teams checks more than Microsoft's
manifest schema does. If it refuses the package, the script shows why, waits for a corrected
package and tries that one, without another sign-in.
Needs PowerShell 7 and the MicrosoftTeams module (8.1.0 or later).

.EXAMPLE
pwsh scripts/upload_teams_app.ps1 -TenantId <Microsoft 365 tenant ID>
#>
param(
    [Parameter(Mandatory)] [guid] $TenantId,
    [string] $Package = "$PSScriptRoot/../appPackage/build/miles.zip",
    [int] $WaitMinutes = 30
)

$Package = (Resolve-Path $Package -ErrorAction Stop).Path

function Read-Manifest {
    $zip = [IO.Compression.ZipFile]::OpenRead($Package)
    try { [IO.StreamReader]::new($zip.GetEntry('manifest.json').Open()).ReadToEnd() | ConvertFrom-Json }
    finally { $zip.Dispose() }
}

function Wait-NewPackage([datetime] $Built) {
    for ($i = 0; (Get-Item $Package).LastWriteTimeUtc -eq $Built; $i++) {
        if ($i -ge 12 * $WaitMinutes) { throw "There was no new package for $WaitMinutes minutes. Nothing was changed." }
        Start-Sleep -Seconds 5
    }
    Start-Sleep -Seconds 1  # until the file is written completely
}

Read-Manifest | Out-Null  # a damaged package stops here, before the sign-in
Write-Host 'Sign in in the browser with an admin account of the Microsoft 365 tenant ...'
$session = Connect-MicrosoftTeams -TenantId "$TenantId" -DisableWAM -ErrorAction Stop
try {
    if ("$($session.TenantId)" -ne "$TenantId") { throw "You signed in to tenant $($session.TenantId), not $TenantId. Nothing was changed." }

    for ($accepted = $false; -not $accepted; ) {
        $built = (Get-Item $Package).LastWriteTimeUtc
        $manifest = Read-Manifest
        $name = "$($manifest.name.short) $($manifest.version)"
        $app = Get-TeamsApp -ExternalId $manifest.id -ErrorAction Stop
        try {
            if ($app) { Set-TeamsApp -Id $app.Id -Path $Package -ErrorAction Stop | Out-Null }
            else { New-TeamsApp -DistributionMethod organization -Path $Package -ErrorAction Stop | Out-Null }
            $accepted = $true
        } catch {
            if ($_.Exception.Message -notmatch 'BadRequest|Conflict') { throw }  # not the package's fault, such as missing rights
            Write-Host "Teams refused $name. $($_.Exception.Message)"
            Write-Host "Correct appPackage/manifest.json (an update also needs a higher 'version') and build the package again."
            Write-Host "This window waits for it, up to $WaitMinutes minutes, and then tries again. You don't sign in again."
            Wait-NewPackage $built
        }
    }
    Write-Host "$($app ? 'Updated to' : 'Added') $name."

    for ($try = 1; -not $app; $try++) {
        if ($try -gt 12) { throw "Teams doesn't list $name yet. Look for it later in Teams, under Apps, Built for your org." }
        Start-Sleep -Seconds 5
        $app = Get-TeamsApp -ExternalId $manifest.id -ErrorAction Stop
    }
    Write-Host 'Done. To use it, open this link where you are signed in to Teams in that tenant, and click Add:'
    Write-Host "https://teams.microsoft.com/l/app/$($app.Id)?tenantId=$TenantId"
} finally {
    Disconnect-MicrosoftTeams -ErrorAction SilentlyContinue | Out-Null
}
