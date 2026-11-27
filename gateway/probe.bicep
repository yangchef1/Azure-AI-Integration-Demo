param apiClientId string
var prefix = resourceGroup().tags['azd-env-name']
var label = '${prefix}-${take(uniqueString(resourceGroup().id),7)}'
resource env 'Microsoft.App/managedEnvironments@2024-03-01' existing = { name: 'cae-${label}' }
resource service 'Microsoft.ApiManagement/service@2024-05-01' existing = { name: 'apim-${label}' }
// Starts only via an explicit job execution; this identity has no Azure RBAC roles.
resource probe 'Microsoft.App/jobs@2024-03-01' = {
  name: 'cps-mcp-read-check'
  location: resourceGroup().location
  tags: resourceGroup().tags
  identity: { type: 'SystemAssigned' }
  properties: {
    environmentId: env.id
    workloadProfileName: 'Consumption'
    configuration: { triggerType: 'Manual', replicaTimeout: 180, replicaRetryLimit: 0, manualTriggerConfig: { parallelism: 1, replicaCompletionCount: 1 } }
    template: {
      containers: [{
        name: 'check'
        image: 'mcr.microsoft.com/azure-cli:2.93.0'
        command: ['python3', '-c']
        args: [loadTextContent('probe.py')]
        resources: { cpu: json('0.25'), memory: '0.5Gi' }
        env: [
          { name: 'DEMO_API_APP_ID', value: apiClientId }
          { name: 'DEMO_GATEWAY', value: service.properties.gatewayUrl }
        ]
      }]
    }
  }
}
output principalId string = probe.identity.principalId
