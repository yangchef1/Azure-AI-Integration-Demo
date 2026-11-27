targetScope = 'subscription'

@minLength(3)
@maxLength(10)
param environmentName string
@allowed(['koreacentral'])
param location string
@minLength(1)
param owner string
@minLength(10)
param deleteAfter string
@minLength(36)
@maxLength(36)
param operatorId string
@secure()
param notificationEmail string
@allowed(['GlobalStandard', 'DataZoneStandard'])
param chatSku string
@description('Whole units of the verified billing currency; azd binds environment variables as strings.')
@minLength(1)
param budgetAmountInBillingCurrency string
param budgetStartUtc string

var tags = {
  'azd-env-name': environmentName
  owner: owner
  purpose: 'demo'
  'delete-after': deleteAfter
}

resource rg 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: 'rg-${environmentName}-demo'
  location: location
  tags: tags
}

module foundation './foundation.bicep' = {
  scope: rg
  name: 'stage-a-foundation'
  params: {
    prefix: environmentName
    location: location
    tags: tags
    operatorId: operatorId
    notificationEmail: notificationEmail
    chatSku: chatSku
    budgetAmount: int(budgetAmountInBillingCurrency)
    budgetStartUtc: budgetStartUtc
  }
}

output AZURE_RESOURCE_GROUP string = rg.name
output AZURE_LOCATION string = location
output DEMO_PROJECT_ENDPOINT string = foundation.outputs.projectEndpoint
output DEMO_APIM_NAME string = foundation.outputs.apimName
output DEMO_SEARCH_NAME string = foundation.outputs.searchName
output DEMO_STORAGE_NAME string = foundation.outputs.storageName
output DEMO_REGISTRY_NAME string = foundation.outputs.registryName
output DEMO_APPS_ENVIRONMENT_ID string = foundation.outputs.environmentId
output DEMO_MOCK_IDENTITY_ID string = foundation.outputs.mockIdentityId
output DEMO_CHAT_DEPLOYMENT string = foundation.outputs.chatDeployment
output DEMO_EMBEDDING_DEPLOYMENT string = foundation.outputs.embeddingDeployment
