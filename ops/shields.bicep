param accountName string
param baseFilters array
resource account 'Microsoft.CognitiveServices/accounts@2025-06-01' existing = { name: accountName }
resource policy 'Microsoft.CognitiveServices/accounts/raiPolicies@2025-06-01' = {
  parent: account
  name: 'cps-design-shields'
  properties: {
    basePolicyName: 'Microsoft.DefaultV2'
    mode: 'Blocking'
    contentFilters: concat(baseFilters, [{
      name: 'Indirect Attack'
      source: 'Prompt'
      enabled: true
      blocking: true
    }])
  }
}
