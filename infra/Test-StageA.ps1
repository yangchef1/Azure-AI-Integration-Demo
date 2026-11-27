[CmdletBinding()]
param([switch]$SyncAzd)
$ErrorActionPreference = 'Stop'
$name = 'rg-cpsrag-demo'
$env:AZURE_CORE_COLLECT_TELEMETRY = 'no'

function Invoke-JsonCLI([string[]]$arguments) {
    $r = & az @arguments --only-show-errors -o json
    if ($LASTEXITCODE -ne 0) { throw "Read failed: az $($arguments[0]) $($arguments[1])" }
    ConvertFrom-Json -InputObject ($r -join "`n")
}
function Check([bool]$ok, [string]$label) {
    if (-not $ok) { throw "Verification failed: $label" }
    Write-Host "PASS $label"
}
function Get-Arm([string]$id, [string]$version) {
    Invoke-JsonCLI @('rest','--method','get','--uri',("https://management.azure.com{0}?api-version={1}" -f $id,$version))
}
function Resource([string]$kind, [string]$version) {
    $match = @($inventory | Where-Object {$_.type -eq $kind})
    if ($match.Count -ne 1) { throw "Expected one instance: $kind" }
    $resource = Get-Arm $match[0].id $version
    $armLocation = $resource.location -replace '\s', ''
    Check ($armLocation -eq 'koreacentral' -and $resource.tags.purpose -eq 'demo' -and $resource.tags.'delete-after' -eq $group.tags.'delete-after') "$kind / KC / demo tags"
    $resource
}

$account = Invoke-JsonCLI @('account','show')
$group = Invoke-JsonCLI @('group','show','-n',$name,'--subscription',$account.id)
Check ($account.environmentName -eq 'AzureCloud' -and $group.tags.'azd-env-name' -eq 'cpsrag' -and $group.location -eq 'koreacentral') 'authorized demo group'
$inventory = Invoke-JsonCLI @('resource','list','-g',$name,'--subscription',$account.id)
$foundry = Resource 'Microsoft.CognitiveServices/accounts' '2025-06-01'
$project = Get-Arm "$($foundry.id)/projects/design" '2025-06-01'
$chat = Get-Arm "$($foundry.id)/deployments/design-chat" '2025-06-01'
$embedding = Get-Arm "$($foundry.id)/deployments/design-embedding" '2025-06-01'
Check ($foundry.kind -eq 'AIServices' -and $foundry.properties.disableLocalAuth -eq $true -and $foundry.properties.allowProjectManagement -eq $true) 'Foundry account / keyless / projects enabled'
Check ($project.properties.provisioningState -eq 'Succeeded' -and $project.location -eq 'koreacentral' -and $null -ne $project.identity.principalId) 'Basic project design / system MI'
Check ($chat.properties.provisioningState -eq 'Succeeded' -and $chat.sku.name -eq 'GlobalStandard' -and $chat.sku.capacity -eq 1 -and $chat.properties.model.name -eq 'gpt-5.4-mini' -and $chat.properties.model.version -eq '2026-03-17') 'chat / exact version, SKU and capacity'
Check ($embedding.properties.provisioningState -eq 'Succeeded' -and $embedding.sku.name -eq 'Standard' -and $embedding.sku.capacity -eq 1 -and $embedding.properties.model.name -eq 'text-embedding-3-large' -and $embedding.properties.model.version -eq '1') 'embedding / exact version, SKU and capacity'
$search = Resource 'Microsoft.Search/searchServices' '2025-05-01'
$store = Resource 'Microsoft.Storage/storageAccounts' '2023-05-01'
$apim = Resource 'Microsoft.ApiManagement/service' '2024-05-01'
$acr = Resource 'Microsoft.ContainerRegistry/registries' '2023-07-01'
$apps = Resource 'Microsoft.App/managedEnvironments' '2024-03-01'
$identity = Resource 'Microsoft.ManagedIdentity/userAssignedIdentities' '2023-01-31'
$insights = Resource 'Microsoft.Insights/components' '2020-02-02'
$law = Resource 'Microsoft.OperationalInsights/workspaces' '2023-09-01'
Check ($search.properties.provisioningState -eq 'Succeeded' -and $search.sku.name -eq 'basic' -and $search.properties.replicaCount -eq 1 -and $search.properties.partitionCount -eq 1 -and $search.properties.disableLocalAuth -eq $true) 'Search Basic 1x1 / keyless'
Check ($store.sku.name -eq 'Standard_LRS' -and $store.properties.allowSharedKeyAccess -eq $false -and $store.properties.allowBlobPublicAccess -eq $false -and $store.properties.minimumTlsVersion -eq 'TLS1_2') 'Storage LRS / OAuth only / no anonymous blobs'
Check ($apim.properties.provisioningState -eq 'Succeeded' -and $apim.sku.name -eq 'BasicV2' -and $apim.sku.capacity -eq 1 -and $null -ne $apim.identity.principalId) 'APIM Basic v2 / one unit / MI'
Check ($acr.properties.provisioningState -eq 'Succeeded' -and $acr.sku.name -eq 'Basic' -and $acr.properties.adminUserEnabled -eq $false) 'ACR Basic / admin disabled'
Check ($apps.properties.provisioningState -eq 'Succeeded' -and @($apps.properties.workloadProfiles | Where-Object {$_.workloadProfileType -eq 'Consumption'}).Count -eq 1) 'Container Apps Consumption environment'
Check ($insights.properties.WorkspaceResourceId -eq $law.id -and $insights.properties.DisableLocalAuth -eq $true -and $law.properties.retentionInDays -eq 30) 'workspace-backed App Insights / Entra ingestion / retention'
$logs = Get-Arm "$($apps.id)/providers/Microsoft.Insights/diagnosticSettings/environment-system-logs" '2021-05-01-preview'
Check ($logs.properties.workspaceId -eq $law.id -and @($logs.properties.logs | Where-Object {$_.category -eq 'ContainerAppSystemLogs' -and $_.enabled}).Count -eq 1) 'ACA system logs destination'
$budget = Get-Arm "$($group.id)/providers/Microsoft.Consumption/budgets/cpsrag-demo-monthly" '2024-08-01'
$thresholds = @($budget.properties.notifications.PSObject.Properties | ForEach-Object {$_.Value} | Where-Object {$_.enabled -and $_.thresholdType -eq 'Actual' -and $_.contactEmails.Count -gt 0} | ForEach-Object {[int]$_.threshold} | Sort-Object)
Check ($budget.properties.amount -eq 46 -and $budget.properties.timeGrain -eq 'Monthly' -and ($thresholds -join ',') -eq '50,80,100') 'USD 46 monthly budget / 50,80,100% notifications'

$assignments = @()
$url = "https://management.azure.com$($group.id)/providers/Microsoft.Authorization/roleAssignments?api-version=2022-04-01"
while ($url) {
    if (-not $url.StartsWith("https://management.azure.com$($group.id)/", [StringComparison]::OrdinalIgnoreCase)) { throw 'Unexpected role assignment page scope.' }
    $page = Invoke-JsonCLI @('rest','--method','get','--uri',$url)
    $assignments += @($page.value | ForEach-Object {$_.properties})
    $url = $page.nextLink
}
function Check-Role($resourceScope, $principal, $role, $label) {
    $found = @($assignments | Where-Object { $_.scope -eq $resourceScope -and $_.principalId -eq $principal -and $_.roleDefinitionId.EndsWith("/$role",[StringComparison]::OrdinalIgnoreCase) })
    Check ($found.Count -ge 1) $label
}
$blobR = '2a2b9908-6ea1-4ae2-8e65-a410df84e7d1'
$blobW = 'ba92f5b4-2d11-453d-a403-e96b0029c9fe'
$modelR = '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd'
$pull = '7f951dda-4ed3-4680-a7ca-43fe172d538d'
$metrics = '3913510d-42f4-4e42-8a64-420c390055eb'
$op = Invoke-JsonCLI @('ad','signed-in-user','show','--query','id')
foreach ($n in @('active-simple','active-layout','mock-state')) {
    $scope = "$($store.id)/blobServices/default/containers/$n"
    $container = Get-Arm $scope '2023-05-01'
    Check ($container.properties.publicAccess -eq 'None') "private container $n"
    if ($n -eq 'mock-state') {
        Check-Role $scope $identity.properties.principalId $blobW 'mock MI / snapshot contributor'
    } else {
        Check-Role $scope $search.identity.principalId $blobR "Search MI / $n reader"
        Check-Role $scope $op $blobW "operator / $n writer"
    }
}
Check-Role $project.id $op '53ca6127-db72-4b80-b1b0-d745d6d5456d' 'operator / Foundry User'
Check-Role $foundry.id $project.identity.principalId $modelR 'project MI / model user'
Check-Role $foundry.id $search.identity.principalId $modelR 'Search MI / model user'
Check-Role $foundry.id $search.identity.principalId 'a97b65f3-24c7-4388-baec-2e87135dc908' 'Search MI / enrichment billing'
Check-Role $search.id $op '7ca78c08-252a-4471-8644-bb5ff32d4ba0' 'operator / Search Service Contributor'
Check-Role $search.id $op '8ebe5a00-799e-43f5-93ac-243d3dce84a7' 'operator / index writer'
Check-Role $acr.id $identity.properties.principalId $pull 'mock MI / AcrPull'
Check-Role $acr.id $project.identity.principalId $pull 'project MI / AcrPull'
Check-Role $insights.id $project.identity.principalId $metrics 'project MI / telemetry publisher'
Check-Role $insights.id $apim.identity.principalId $metrics 'gateway MI / telemetry publisher'

if ($SyncAzd) {
    Push-Location (Split-Path $PSScriptRoot -Parent)
    try {
        $env:AZD_CONFIG_DIR = Join-Path (Get-Location) '.azure\azd-cli-config'
        $cfg = azd env get-values -e cpsrag -o json --no-prompt 2>$null | ConvertFrom-Json
        if ($LASTEXITCODE -ne 0 -or $cfg.AZURE_SUBSCRIPTION_ID -ne $account.id) { throw 'Unsafe local azd target.' }
        $outputs = @{
            AZURE_RESOURCE_GROUP=$group.name; DEMO_APIM_NAME=$apim.name; DEMO_SEARCH_NAME=$search.name
            DEMO_STORAGE_NAME=$store.name; DEMO_REGISTRY_NAME=$acr.name; DEMO_APPS_ENVIRONMENT_ID=$apps.id
            DEMO_MOCK_IDENTITY_ID=$identity.id; DEMO_CHAT_DEPLOYMENT='design-chat'; DEMO_EMBEDDING_DEPLOYMENT='design-embedding'
            DEMO_PROJECT_ENDPOINT="https://$($foundry.name).services.ai.azure.com/api/projects/design"
        }
        foreach ($k in $outputs.Keys) {
            $null = azd env set $k $outputs[$k] -e cpsrag --no-prompt
            if ($LASTEXITCODE -ne 0) { throw "Could not sync $k to azd" }
        }
        Write-Host 'Verified outputs synced to the ignored local azd environment; no cloud writes.'
    } finally { Pop-Location }
}
