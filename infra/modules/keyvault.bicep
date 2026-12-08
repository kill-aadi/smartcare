// Key Vault in RBAC mode. It creates no secret: infra/up.sh sets django-secret-key once, so
// redeploying never rotates it (which would log everyone out).
param location string
param name string
param webPrincipalId string
param ownerObjectId string
@description('GitHub deploy identity; empty skips its role')
param githubPrincipalId string = ''

var secretsUser = '4633458b-17de-408a-b874-0445c86b69e6'
var secretsOfficer = 'b86a8fe4-44ce-4948-aee5-eccb2c155cd7'

resource kv 'Microsoft.KeyVault/vaults@2025-05-01' = {
  name: name
  location: location
  properties: {
    tenantId: tenant().tenantId
    sku: { family: 'A', name: 'standard' }
    enableRbacAuthorization: true
    enableSoftDelete: true
    softDeleteRetentionInDays: 7 // purge protection stays off so infra/down.sh can purge it
  }
}

resource webReads 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: kv
  name: guid(kv.id, webPrincipalId, secretsUser)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', secretsUser)
    principalId: webPrincipalId
    principalType: 'ServicePrincipal'
  }
}

resource ownerManages 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: kv
  name: guid(kv.id, ownerObjectId, secretsOfficer)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', secretsOfficer)
    principalId: ownerObjectId
    principalType: 'User'
  }
}

resource githubManages 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(githubPrincipalId)) {
  scope: kv
  name: guid(kv.id, githubPrincipalId, secretsOfficer)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', secretsOfficer)
    principalId: githubPrincipalId
    principalType: 'ServicePrincipal'
  }
}

output name string = kv.name
output vaultUri string = kv.properties.vaultUri
