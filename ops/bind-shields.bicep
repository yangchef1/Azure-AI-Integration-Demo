param accountName string
resource account 'Microsoft.CognitiveServices/accounts@2025-06-01' existing = { name: accountName }
resource deployment 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = {
  parent: account
  name: 'design-chat'
  sku: { name: 'GlobalStandard', capacity: 1 }
  properties: {
    currentCapacity: 1
    model: { format: 'OpenAI', name: 'gpt-5.4-mini', version: '2026-03-17' }
    versionUpgradeOption: 'NoAutoUpgrade'
    raiPolicyName: 'cps-design-shields'
  }
}
