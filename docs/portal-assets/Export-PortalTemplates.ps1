[CmdletBinding()]
param([string]$Bicep)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
if (-not $Bicep) {
    $cmd = Get-Command bicep -ErrorAction SilentlyContinue
    if ($cmd) { $Bicep = $cmd.Source }
    else { $Bicep = Join-Path $HOME '.azure\bin\bicep.exe' }
}
if (-not (Test-Path -LiteralPath $Bicep -PathType Leaf)) { throw 'An installed Bicep CLI is required.' }
$sources = [ordered]@{
    'foundation' = 'infra\foundation.bicep'
    'mock-app' = 'infra\mock-app.bicep'
    'gateway' = 'gateway\main.bicep'
}
$utf8 = New-Object System.Text.UTF8Encoding($false)
foreach ($name in $sources.Keys) {
    $out = Join-Path $PSScriptRoot ($name + '.json')
    & $Bicep build (Join-Path $root $sources[$name]) --outfile $out
    if ($LASTEXITCODE -ne 0) { throw "Bicep compilation failed: $name" }
    if ($name -eq 'foundation') {
        $t = [IO.File]::ReadAllText($out, $utf8) | ConvertFrom-Json
        $stores = @($t.resources | Where-Object { $_.type -eq 'Microsoft.Storage/storageAccounts' })
        if ($stores.Count -ne 1) { throw 'Expected one Storage account in the foundation template.' }
        # The documentation kit must not inherit an unspecified public-access default.
        $stores[0].properties | Add-Member -NotePropertyName publicNetworkAccess -NotePropertyValue 'Disabled' -Force
        $t.parameters.location | Add-Member -NotePropertyName allowedValues -NotePropertyValue @('koreacentral') -Force
        $t.parameters.tags | Add-Member -NotePropertyName defaultValue -NotePropertyValue '[resourceGroup().tags]' -Force
        $t.parameters.prefix | Add-Member -NotePropertyName defaultValue -NotePropertyValue "[resourceGroup().tags['azd-env-name']]" -Force
        # templateHash is a Bicep build fingerprint; it no longer identifies this hardened derivative.
        $t.metadata._generator.PSObject.Properties.Remove('templateHash')
        [IO.File]::WriteAllText($out, (ConvertTo-Json -InputObject $t -Depth 100) + "`n", $utf8)
    }
    Write-Output "$name.json - local export only"
}
