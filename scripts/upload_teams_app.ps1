<#
.SYNOPSIS
Adds Miles to the Microsoft 365 tenant's own Teams apps, or updates it there (quickstart, section 3.5).

.DESCRIPTION
A browser opens: sign in as a Teams Administrator or Global Administrator of the Microsoft 365
tenant. At the end it prints the link that opens Miles in Teams, where people click Add.
Build the package first, with scripts/build_app_package.py.
Needs PowerShell 7 and the MicrosoftTeams module (8.1.0 or later).

.EXAMPLE
pwsh scripts/upload_teams_app.ps1 -TenantId <Microsoft 365 tenant ID>
#>
param(
    [Parameter(Mandatory)] [guid] $TenantId,
    [string] $Package = "$PSScriptRoot/../appPackage/build/miles.zip"
)

$Package = (Resolve-Path $Package -ErrorAction Stop).Path
$zip = [IO.Compression.ZipFile]::OpenRead($Package)
try { $manifest = [IO.StreamReader]::new($zip.GetEntry('manifest.json').Open()).ReadToEnd() | ConvertFrom-Json }
finally { $zip.Dispose() }
$name = "$($manifest.name.short) $($manifest.version)"

Write-Host 'Sign in in the browser with an admin account of the Microsoft 365 tenant ...'
$session = Connect-MicrosoftTeams -TenantId "$TenantId" -DisableWAM -ErrorAction Stop
try {
    if ("$($session.TenantId)" -ne "$TenantId") { throw "You signed in to tenant $($session.TenantId), not $TenantId. Nothing was changed." }

    $app = Get-TeamsApp -ExternalId $manifest.id -ErrorAction Stop
    if ($app) {
        try { Set-TeamsApp -Id $app.Id -Path $Package -ErrorAction Stop | Out-Null }
        catch { throw "Teams didn't take $name. If it already has this version, raise 'version' in appPackage/manifest.json and build the package again. Teams said: $($_.Exception.Message)" }
        Write-Host "Updated to $name."
    } else {
        New-TeamsApp -DistributionMethod organization -Path $Package -ErrorAction Stop | Out-Null
        Write-Host "Added $name."
        for ($try = 1; -not $app; $try++) {
            if ($try -gt 12) { throw "Teams doesn't list $name yet. Look for it later in Teams, under Apps, Built for your org." }
            Start-Sleep -Seconds 5
            $app = Get-TeamsApp -ExternalId $manifest.id -ErrorAction Stop
        }
    }
    Write-Host 'Done. To use it, open this link where you are signed in to Teams in that tenant, and click Add:'
    Write-Host "https://teams.microsoft.com/l/app/$($app.Id)?tenantId=$TenantId"
} finally {
    Disconnect-MicrosoftTeams -ErrorAction SilentlyContinue | Out-Null
}
