// Log Analytics for Container Apps logs. App Insights arrives in M12.
param location string
param name string

resource law 'Microsoft.OperationalInsights/workspaces@2025-07-01' = {
  name: name
  location: location
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
    workspaceCapping: { dailyQuotaGb: json('0.3') } // cost guard: ingestion stops at 0.3 GB a day
  }
}

output id string = law.id
output name string = law.name
