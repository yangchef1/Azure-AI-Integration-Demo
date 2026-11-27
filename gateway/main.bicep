param apiClientId string
param apiEndpoint string
param agentAObjectId string = 'disabled-agent-A'
param agentBObjectId string = 'disabled-agent-B'
param reviewerObjectId string = 'disabled-human-review'
var prefix = resourceGroup().tags['azd-env-name']
var label = '${prefix}-${take(uniqueString(resourceGroup().id), 7)}'
resource service 'Microsoft.ApiManagement/service@2024-05-01' existing = { name: 'apim-${label}' }
resource foundry 'Microsoft.CognitiveServices/accounts@2025-06-01' existing = { name: 'ai-${label}' }
resource project 'Microsoft.CognitiveServices/accounts/projects@2025-06-01' existing = { parent: foundry, name: 'design' }
resource insights 'Microsoft.Insights/components@2020-02-02' existing = { name: 'appi-${label}' }
module probe './probe.bicep' = {
  name: 'stage-d-check-job'
  params: { apiClientId: apiClientId }
}
var identified = replace(replace(replace(replace(loadTextContent('auth.xml'), '__TENANT__', tenant().tenantId), '__API__', apiClientId), '__PROJECT__', project.identity.principalId), '__PROBE__', probe.outputs.principalId)
resource boundary 'Microsoft.ApiManagement/service/policies@2024-05-01' = {
  parent: service
  name: 'policy'
  properties: {
    format: 'rawxml'
    value: replace(replace(replace(identified, '__AGENT_A__', agentAObjectId), '__AGENT_B__', agentBObjectId), '__REVIEWER__', reviewerObjectId)
  }
}
resource logger 'Microsoft.ApiManagement/service/loggers@2024-05-01' = {
  parent: service
  name: 'cps-insights'
  properties: {
    loggerType: 'applicationInsights'
    resourceId: insights.id
    credentials: { connectionString: insights.properties.ConnectionString, identityClientId: 'SystemAssigned' }
    isBuffered: true
  }
}
var noPayload = { body: { bytes: 0 }, headers: [] }
resource diagnostic 'Microsoft.ApiManagement/service/diagnostics@2024-05-01' = {
  parent: service
  name: 'applicationinsights'
  properties: {
    loggerId: logger.id
    alwaysLog: 'allErrors'
    verbosity: 'information'
    logClientIp: false
    sampling: { samplingType: 'fixed', percentage: 100 }
    frontend: { request: noPayload, response: noPayload }
    backend: { request: noPayload, response: noPayload }
    httpCorrelationProtocol: 'W3C'
  }
}
var imports = [
  { id: 'cps-erp', path: 'erp', spec: loadTextContent('erp.json') }
  { id: 'cps-plm', path: 'plm', spec: loadTextContent('plm.json') }
  { id: 'cps-review', path: 'review', spec: loadTextContent('human.json') }
]
@batchSize(1)
resource rest 'Microsoft.ApiManagement/service/apis@2024-05-01' = [for a in imports: {
  parent: service
  name: a.id
  properties: {
    displayName: a.id
    path: a.path
    serviceUrl: '${apiEndpoint}/${a.path}'
    protocols: ['https']
    subscriptionRequired: false
    format: 'openapi+json'
    value: a.spec
  }
  dependsOn: [boundary, diagnostic]
}]
var servers = ['plm-read', 'plm-write']
@batchSize(1)
resource mcp 'Microsoft.ApiManagement/service/apis@2025-09-01-preview' = [for s in servers: {
  parent: service
  name: 'cps-${s}'
  properties: {
    type: 'mcp'
    displayName: s
    path: s
    protocols: ['https']
    subscriptionRequired: false
  }
  dependsOn: [rest]
}]
var tools = [
  { server: 0, op: 'getDrawingRevisions', description: '도면 상태 및 개정 이력 읽기' }
  { server: 0, op: 'getBom', description: '확정한 도면 개정에 대한 BOM 행 읽기' }
  { server: 0, op: 'getEcr', description: '등록 번호로 ECR 읽기' }
  { server: 1, op: 'createEcr', description: '사람이 승인한 동일한 변경을 ECR로 등록' }
]
@batchSize(1)
resource bindings 'Microsoft.ApiManagement/service/apis/tools@2025-09-01-preview' = [for t in tools: {
  name: '${service.name}/${mcp[t.server].name}/${t.op}'
  properties: {
    displayName: t.op
    description: t.description
    operationId: '${rest[1].id}/operations/${t.op}'
  }
}]
