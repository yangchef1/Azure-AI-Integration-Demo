param foundryName string
param registryName string
param insightsName string
param operatorId string
param location string = resourceGroup().location
param tags object = resourceGroup().tags

resource account 'Microsoft.CognitiveServices/accounts@2025-06-01' existing = { name: foundryName }
resource registry 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = { name: registryName }
resource insights 'Microsoft.Insights/components@2020-02-02' existing = { name: insightsName }

resource project 'Microsoft.CognitiveServices/accounts/projects@2025-06-01' = {
  parent: account
  name: 'design'
  location: location
  tags: tags
  identity: { type: 'SystemAssigned' }
  properties: { displayName: 'Contoso Design Demo' }
}

var userRole = '53ca6127-db72-4b80-b1b0-d745d6d5456d'
var inferenceRole = '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd'
var pullRole = '7f951dda-4ed3-4680-a7ca-43fe172d538d'
var telemetryRole = '3913510d-42f4-4e42-8a64-420c390055eb'

resource operatorProject 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: project
  name: guid(project.id, operatorId, userRole)
  properties: {
    principalType: 'User'
    principalId: operatorId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', userRole)
  }
}
resource projectModel 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: account
  name: guid(account.id, project.id, inferenceRole)
  properties: {
    principalType: 'ServicePrincipal'
    principalId: project.identity.principalId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', inferenceRole)
  }
}
resource hostedPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: registry
  name: guid(registry.id, project.id, pullRole)
  properties: {
    principalType: 'ServicePrincipal'
    principalId: project.identity.principalId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', pullRole)
  }
}
resource projectTelemetry 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: insights
  name: guid(insights.id, project.id, telemetryRole)
  properties: {
    principalType: 'ServicePrincipal'
    principalId: project.identity.principalId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', telemetryRole)
  }
}
