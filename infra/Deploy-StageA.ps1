[CmdletBinding()]
param(
    [ValidateSet('Preview','Apply')] [string]$Mode = 'Preview',
    [ValidateSet('azd','AzureCLI')] [string]$Provisioner = 'azd',
    [Parameter(Mandatory)] [ValidateSet('USD')] [string]$VerifiedBillingCurrency
)

$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$envName = 'cpsrag'
$region = 'koreacentral'
$group = "rg-$envName-demo"
$env:AZURE_CORE_COLLECT_TELEMETRY = 'no'
$env:AZURE_DEV_COLLECT_TELEMETRY = 'no'
$env:AZD_CONFIG_DIR = Join-Path $root '.azure\azd-cli-config'
$env:PATH = (Join-Path $HOME '.azure\bin') + ';' + $env:PATH

function Invoke-Cli([string]$command, [string[]]$arguments) {
    $ErrorActionPreference = 'Continue'
    $output = @(& $command @arguments 2>&1)
    $code = $LASTEXITCODE
    if ($code -ne 0) {
        $message = ($output -join ' ') -replace '[\w.+#%-]+@[\w.-]+','[email]' -replace '[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}','[id]'
        throw "$command failed ($code): $($message.Substring(0,[Math]::Min(2000,$message.Length)))"
    }
    ($output | Where-Object { $_ -isnot [System.Management.Automation.ErrorRecord] }) -join "`n"
}

Push-Location $root
try {
    $account = (Invoke-Cli az @('account','show','--only-show-errors','-o','json')) | ConvertFrom-Json
    if ($account.environmentName -ne 'AzureCloud' -or $account.state -ne 'Enabled' -or $account.user.type -ne 'user') {
        throw 'An enabled AzureCloud CLI user account is required.'
    }
    $sub = $account.id
    $groupId = "/subscriptions/$sub/resourceGroups/$group"
    $existsArgs = @('group','exists','-n',$group,'--subscription',$sub,'--only-show-errors','-o','tsv')
    if ((Invoke-Cli az $existsArgs).Trim() -ne 'false') { throw 'Target RG already exists: inspect it before any new deployment.' }
    $operator = (Invoke-Cli az @('ad','signed-in-user','show','--query','{id:id,mail:mail,upn:userPrincipalName}','--only-show-errors','-o','json')) | ConvertFrom-Json
    $mail = $operator.mail
    if (-not $mail) { $mail = $operator.upn }
    if (-not ($operator.id -as [guid]) -or $mail -notmatch '^[^@\s]+@[^@\s]+\.[^@\s]+$' -or $mail -match '#EXT#') {
        throw 'Cannot resolve the signed-in operator and budget notification address.'
    }
    [void](Invoke-Cli azd @('config','set','auth.useAzCliAuth','true'))
    $envFile = Join-Path $root ".azure\$envName\.env"
    if (-not (Test-Path -LiteralPath $envFile)) {
        [void](Invoke-Cli azd @('env','new',$envName,'--subscription',$sub,'--location',$region,'--no-prompt'))
    }
    $azdValues = (Invoke-Cli azd @('env','get-values','-e',$envName,'-o','json','--no-prompt')) | ConvertFrom-Json
    if ($azdValues.AZURE_SUBSCRIPTION_ID -ne $sub -or $azdValues.AZURE_LOCATION -ne $region -or $azdValues.AZURE_ENV_NAME -ne $envName) {
        throw 'azd environment differs from the approved active CLI subscription, environment name or region.'
    }
    $expiry = $azdValues.DEMO_DELETE_AFTER
    if (-not $expiry) {
        $expiry = [datetimeoffset]::UtcNow.AddHours(48).ToOffset([timespan]::FromHours(9)).ToString('yyyy-MM-ddTHH:mm:sszzz')
        [void](Invoke-Cli azd @('env','set','DEMO_DELETE_AFTER',$expiry,'-e',$envName,'--no-prompt'))
    }
    $remaining = [datetimeoffset]::Parse($expiry) - [datetimeoffset]::UtcNow
    if ($remaining.TotalMinutes -lt 30 -or $remaining.TotalHours -gt 48.01) { throw 'Invalid or expired 48-hour run window; not extending it.' }

    $values = @{
        AZURE_ENV_NAME=$envName; AZURE_LOCATION=$region; DEMO_OWNER='cps-demo-operator'
        DEMO_CHAT_SKU='GlobalStandard'; DEMO_DELETE_AFTER=$expiry
        DEMO_BUDGET_AMOUNT='46'; DEMO_BUDGET_START_UTC=[datetime]::UtcNow.ToString("yyyy-MM-01'T'00:00:00'Z'")
        DEMO_OPERATOR_ID=$operator.id; DEMO_NOTIFICATION_EMAIL=$mail
    }
    $bindings = (Get-Content -Raw -LiteralPath 'infra\main.parameters.json' | ConvertFrom-Json).parameters
    $cliParams = @()
    foreach ($binding in $bindings.PSObject.Properties) {
        $key = $binding.Value.value.Trim('$','{','}')
        if (-not $values.ContainsKey($key)) { throw "Missing azd binding: $key" }
        if ($azdValues.PSObject.Properties.Name -contains $key -and $azdValues.$key -ne $values[$key]) {
            throw "Conflicting existing azd value: $key"
        }
        [Environment]::SetEnvironmentVariable($key, $values[$key], 'Process')
        $cliParams += "$($binding.Name)=$($values[$key])"
    }
    $args = @('deployment','sub','what-if','--name','cpsrag-stage-a-preview','--location',$region,'--subscription',$sub,'--template-file','infra\main.bicep','--parameters') +
        $cliParams + @('--result-format','FullResourcePayloads','--no-pretty-print','--only-show-errors','-o','json')
    $preview = (Invoke-Cli az $args) | ConvertFrom-Json
    if ($preview.error -or $preview.status -ne 'Succeeded' -or -not $preview.changes.Count) { throw 'No successful, nonempty ARM what-if.' }
    $incoming = @($preview.changes | Where-Object { $_.changeType -notin @('NoChange','Ignore') })
    $invalid = @($incoming | Where-Object {
        $_.changeType -ne 'Create' -or ($_.resourceId -ne $groupId -and -not $_.resourceId.StartsWith("$groupId/", [StringComparison]::OrdinalIgnoreCase))
    })
    $incoming | Group-Object changeType | ForEach-Object { Write-Host "what-if $($_.Name): $($_.Count)" }
    if ($invalid.Count -or -not @($incoming | Where-Object {$_.resourceId -eq $groupId}).Count) {
        throw 'What-if did not consist exclusively of new resources in the approved new group.'
    }
    Write-Host "Scope $group; budget $VerifiedBillingCurrency 46; delete-after $expiry"
    if ($Mode -eq 'Apply') {
        if ((Invoke-Cli az $existsArgs).Trim() -ne 'false') { throw 'Target appeared after preview; refusing to deploy.' }
        Write-Host "Provisioning via $Provisioner with the same Azure CLI identity."
        if ($Provisioner -eq 'azd') {
            [void](Invoke-Cli azd @('provision','-e',$envName,'--no-prompt'))
        } else {
            $create = @('deployment','sub','create','--name','cpsrag-stage-a','--location',$region,'--subscription',$sub,'--template-file','infra\main.bicep','--parameters') +
                $cliParams + @('--only-show-errors','-o','json')
            $deployed = (Invoke-Cli az $create) | ConvertFrom-Json
            if ($deployed.properties.provisioningState -ne 'Succeeded') { throw 'Stage A ARM deployment did not succeed.' }
            foreach ($out in $deployed.properties.outputs.PSObject.Properties) {
                if ($out.Name -match '^(DEMO_|AZURE_(LOCATION|RESOURCE_GROUP)$)' -and $out.Value.type -eq 'String') {
                    [void](Invoke-Cli azd @('env','set',$out.Name,$out.Value.value,'-e',$envName,'--no-prompt'))
                }
            }
        }
        Write-Host 'Provisioning returned success. Verify ARM resource and deployment states.'
    }
} finally {
    Pop-Location
}
