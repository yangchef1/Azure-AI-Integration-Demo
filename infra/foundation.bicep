param prefix string
param location string = resourceGroup().location
param tags object
param operatorId string
@secure()
param notificationEmail string
@allowed(['GlobalStandard', 'DataZoneStandard'])
param chatSku string
@minValue(1)
param budgetAmount int
param budgetStartUtc string

var suffix = uniqueString(resourceGroup().id)
var shortName = '${prefix}${take(suffix, 10)}'
var label = '${prefix}-${take(suffix, 7)}'
var sourceNames = ['active-simple', 'active-layout']
var roles = {
  aiUser: 'a97b65f3-24c7-4388-baec-2e87135dc908'
  openAiUser: '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd'
  blobReader: '2a2b9908-6ea1-4ae2-8e65-a410df84e7d1'
  blobWriter: 'ba92f5b4-2d11-453d-a403-e96b0029c9fe'
  searchService: '7ca78c08-252a-4471-8644-bb5ff32d4ba0'
  indexWriter: '8ebe5a00-799e-43f5-93ac-243d3dce84a7'
  pull: '7f951dda-4ed3-4680-a7ca-43fe172d538d'
  telemetry: '3913510d-42f4-4e42-8a64-420c390055eb'
}

resource budget 'Microsoft.Consumption/budgets@2024-08-01' = {
  name: '${prefix}-demo-monthly'
  properties: {
    amount: budgetAmount
    category: 'Cost'
    timeGrain: 'Monthly'
    timePeriod: { startDate: budgetStartUtc }
    notifications: toObject([50, 80, 100], p => 'actual${p}', p => {
      enabled: true
      operator: 'GreaterThanOrEqualTo'
      threshold: p
      thresholdType: 'Actual'
      contactEmails: [notificationEmail]
    })
  }
}

resource foundry 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  name: 'ai-${label}'
  location: location
  tags: tags
  kind: 'AIServices'
  sku: { name: 'S0' }
  identity: { type: 'SystemAssigned' }
  properties: {
    allowProjectManagement: true
    customSubDomainName: 'ai-${label}'
    disableLocalAuth: true
    publicNetworkAccess: 'Enabled'
  }
  dependsOn: [budget]
}
resource chat 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = {
  parent: foundry
  name: 'design-chat'
  sku: { name: chatSku, capacity: 1 }
  properties: {
    model: { format: 'OpenAI', name: 'gpt-5.4-mini', version: '2026-03-17' }
    versionUpgradeOption: 'NoAutoUpgrade'
  }
}
// Serialize deployments on one account; do not silently switch model, version or region.
resource embedding 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = {
  parent: foundry
  name: 'design-embedding'
  sku: { name: 'Standard', capacity: 1 }
  properties: {
    model: { format: 'OpenAI', name: 'text-embedding-3-large', version: '1' }
    versionUpgradeOption: 'NoAutoUpgrade'
  }
  dependsOn: [chat]
}

resource search 'Microsoft.Search/searchServices@2025-05-01' = {
  name: 'srch-${label}'
  location: location
  tags: tags
  sku: { name: 'basic' }
  identity: { type: 'SystemAssigned' }
  properties: {
    replicaCount: 1
    partitionCount: 1
    disableLocalAuth: true
    semanticSearch: 'free'
    publicNetworkAccess: 'enabled'
    hostingMode: 'Default'
  }
  dependsOn: [embedding]
}
resource storage 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: 'st${shortName}'
  location: location
  tags: tags
  kind: 'StorageV2'
  sku: { name: 'Standard_LRS' }
  properties: {
    accessTier: 'Hot'
    allowBlobPublicAccess: false
    allowSharedKeyAccess: false
    defaultToOAuthAuthentication: true
    minimumTlsVersion: 'TLS1_2'
    supportsHttpsTrafficOnly: true
  }
  dependsOn: [budget]
}
resource blobs 'Microsoft.Storage/storageAccounts/blobServices@2023-05-01' = {
  parent: storage
  name: 'default'
  properties: {}
}
resource sources 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = [for sourceName in sourceNames: {
  parent: blobs
  name: sourceName
  properties: { publicAccess: 'None' }
}]
resource snapshots 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = {
  parent: blobs
  name: 'mock-state'
  properties: { publicAccess: 'None' }
}

resource workspace 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: 'log-${label}'
  location: location
  tags: tags
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
    workspaceCapping: { dailyQuotaGb: json('0.25') }
  }
  dependsOn: [budget]
}
resource insights 'Microsoft.Insights/components@2020-02-02' = {
  name: 'appi-${label}'
  location: location
  tags: tags
  kind: 'web'
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: workspace.id
    IngestionMode: 'LogAnalytics'
    DisableLocalAuth: true
  }
}
resource appsEnvironment 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: 'cae-${label}'
  location: location
  tags: tags
  properties: {
    zoneRedundant: false
    workloadProfiles: [{ name: 'Consumption', workloadProfileType: 'Consumption' }]
    appLogsConfiguration: { destination: 'azure-monitor' }
  }
  dependsOn: [budget]
}
resource envLogs 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = {
  name: 'environment-system-logs'
  scope: appsEnvironment
  properties: {
    workspaceId: workspace.id
    logAnalyticsDestinationType: 'Dedicated'
    logs: [{ category: 'ContainerAppSystemLogs', enabled: true }]
  }
}
resource registry 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: 'cr${shortName}'
  location: location
  tags: tags
  sku: { name: 'Basic' }
  properties: { adminUserEnabled: false }
  dependsOn: [budget]
}
resource mockIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'id-mock-${label}'
  location: location
  tags: tags
}
resource apim 'Microsoft.ApiManagement/service@2024-05-01' = {
  name: 'apim-${label}'
  location: location
  tags: tags
  sku: { name: 'BasicV2', capacity: 1 }
  identity: { type: 'SystemAssigned' }
  properties: {
    publisherName: 'Contoso Power Systems Demo'
    // Demo portal metadata is not the private recipient for billing alerts.
    publisherEmail: 'apim@contoso.example'
  }
  // Do not start the largest fixed-cost resource until both model deployments work.
  dependsOn: [embedding]
}

// The provider locks the account for child writes, including project creation.
module projectSetup './project.bicep' = {
  name: 'stage-a-project'
  params: {
    foundryName: foundry.name
    registryName: registry.name
    insightsName: insights.name
    operatorId: operatorId
    location: location
    tags: tags
  }
  dependsOn: [embedding]
}
resource searchFoundryRoles 'Microsoft.Authorization/roleAssignments@2022-04-01' = [for role in [roles.aiUser, roles.openAiUser]: {
  name: guid(foundry.id, search.id, role)
  scope: foundry
  properties: {
    principalType: 'ServicePrincipal'
    principalId: search.identity.principalId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', role)
  }
}]
resource sourceRead 'Microsoft.Authorization/roleAssignments@2022-04-01' = [for (sourceName, i) in sourceNames: {
  name: guid(storage.id, sourceName, search.id, roles.blobReader)
  scope: sources[i]
  properties: {
    principalType: 'ServicePrincipal'
    principalId: search.identity.principalId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.blobReader)
  }
}]
resource sourceUpload 'Microsoft.Authorization/roleAssignments@2022-04-01' = [for (sourceName, i) in sourceNames: {
  name: guid(storage.id, sourceName, operatorId, roles.blobWriter)
  scope: sources[i]
  properties: {
    principalType: 'User'
    principalId: operatorId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.blobWriter)
  }
}]
resource snapshotWrite 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(snapshots.id, mockIdentity.id, roles.blobWriter)
  scope: snapshots
  properties: {
    principalType: 'ServicePrincipal'
    principalId: mockIdentity.properties.principalId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.blobWriter)
  }
}
resource operatorSearch 'Microsoft.Authorization/roleAssignments@2022-04-01' = [for role in [roles.searchService, roles.indexWriter]: {
  name: guid(search.id, operatorId, role)
  scope: search
  properties: {
    principalType: 'User'
    principalId: operatorId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', role)
  }
}]
resource mockPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(registry.id, mockIdentity.id, roles.pull)
  scope: registry
  properties: {
    principalType: 'ServicePrincipal'
    principalId: mockIdentity.properties.principalId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.pull)
  }
}
resource gatewayTelemetry 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(insights.id, apim.id, roles.telemetry)
  scope: insights
  properties: {
    principalType: 'ServicePrincipal'
    principalId: apim.identity.principalId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.telemetry)
  }
}

output projectEndpoint string = 'https://${foundry.name}.services.ai.azure.com/api/projects/design'
output apimName string = apim.name
output searchName string = search.name
output storageName string = storage.name
output registryName string = registry.name
output environmentId string = appsEnvironment.id
output mockIdentityId string = mockIdentity.id
output chatDeployment string = chat.name
output embeddingDeployment string = embedding.name
