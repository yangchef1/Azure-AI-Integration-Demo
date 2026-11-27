param apiClientId string
param imageDigest string
param reviewerObjectIds array = []
var prefix = resourceGroup().tags['azd-env-name']
var suffix = uniqueString(resourceGroup().id)
var label = '${prefix}-${take(suffix, 7)}'
var shortName = '${prefix}${take(suffix, 10)}'
resource env 'Microsoft.App/managedEnvironments@2024-03-01' existing = { name: 'cae-${label}' }
resource id 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = { name: 'id-mock-${label}' }
resource registry 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = { name: 'cr${shortName}' }
resource apim 'Microsoft.ApiManagement/service@2024-05-01' existing = { name: 'apim-${label}' }
resource api 'Microsoft.App/containerApps@2024-03-01' = {
  name: 'cps-mock'
  location: resourceGroup().location
  tags: resourceGroup().tags
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: { '${id.id}': {} }
  }
  properties: {
    managedEnvironmentId: env.id
    workloadProfileName: 'Consumption'
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: { external: true, allowInsecure: false, targetPort: 8000, transport: 'auto' }
      registries: [{ server: registry.properties.loginServer, identity: id.id }]
    }
    template: {
      scale: { minReplicas: 0, maxReplicas: 1 }
      containers: [{
        name: 'mock'
        image: '${registry.properties.loginServer}/cps-mock@${imageDigest}'
        resources: { cpu: json('0.5'), memory: '1Gi' }
        env: [
          { name: 'AZURE_CLIENT_ID', value: id.properties.clientId }
          { name: 'DEMO_TENANT_ID', value: tenant().tenantId }
          { name: 'DEMO_API_APP_ID', value: apiClientId }
          { name: 'DEMO_APIM_OID', value: apim.identity.principalId }
          { name: 'DEMO_STORAGE_NAME', value: 'st${shortName}' }
          { name: 'DEMO_REVIEWER_OIDS', value: join(reviewerObjectIds, ',') }
        ]
        probes: [{ type: 'Readiness', httpGet: { path: '/health', port: 8000 } }]
      }]
    }
  }
}
output hostname string = api.properties.configuration.ingress.fqdn
