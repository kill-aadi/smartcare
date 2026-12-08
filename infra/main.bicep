// SmartCare v2 ("demo"): everything lives in one resource group, so teardown is deleting it.
// Deploy with infra/up.sh; parameters come from main.bicepparam (environment variables, nothing personal).
targetScope = 'resourceGroup'

param location string = resourceGroup().location
@description('Entra object ID of the owner: Postgres admin and Key Vault secrets officer')
param ownerObjectId string
@description('The owner\'s sign-in name (UPN), shown as the Postgres admin name')
param ownerPrincipalName string
@description('Where budget alerts go')
param budgetEmail string
@description('Budget start (yyyy-MM-01): the existing budget\'s date, or this month for a new one (infra/up.sh)')
param budgetStartDate string
@description('Service principal GitHub Actions signs in as (OIDC); empty skips its roles')
param githubPrincipalId string = ''
@description('false: create everything except the Container Apps (first run, before an image exists)')
param deployApps bool = true
@description('Image for the web app and jobs; required when deployApps is true')
param webImage string = ''
@description('Extra host names for ALLOWED_HOSTS, comma-separated')
param allowedHosts string = ''

var prefix = 'smartcare-demo'
var suffix = uniqueString(resourceGroup().id)

var webAppName = 'ca-smartcare-web'
var migrateJobName = 'caj-smartcare-migrate'
var seedJobName = 'caj-smartcare-seed'

module monitoring 'modules/monitoring.bicep' = {
  name: 'monitoring'
  params: { location: location, name: 'log-${prefix}' }
}

module identity 'modules/identity.bicep' = {
  name: 'identity'
  params: { location: location, name: 'id-${prefix}-web' }
}

module registry 'modules/registry.bicep' = {
  name: 'registry'
  params: {
    location: location
    name: 'acrsmartcare${suffix}'
    webPrincipalId: identity.outputs.principalId
    githubPrincipalId: githubPrincipalId
  }
}

module keyvault 'modules/keyvault.bicep' = {
  name: 'keyvault'
  params: {
    location: location
    name: 'kv-smartcare-${take(suffix, 8)}'
    webPrincipalId: identity.outputs.principalId
    ownerObjectId: ownerObjectId
    githubPrincipalId: githubPrincipalId
  }
}

module postgres 'modules/postgres.bicep' = {
  name: 'postgres'
  params: {
    location: location
    name: 'psql-${prefix}-${take(suffix, 6)}'
    ownerObjectId: ownerObjectId
    ownerPrincipalName: ownerPrincipalName
    webPrincipalId: identity.outputs.principalId
    webIdentityName: identity.outputs.name
  }
}

module storage 'modules/storage.bicep' = {
  name: 'storage'
  params: {
    location: location
    name: 'stsmartcare${take(suffix, 13)}'
    webPrincipalId: identity.outputs.principalId
  }
}

module budget 'modules/budget.bicep' = {
  name: 'budget'
  params: { amount: 10, contactEmail: budgetEmail, startDate: budgetStartDate }
}

module ciAccess 'modules/ci-access.bicep' = if (!empty(githubPrincipalId)) {
  name: 'ci-access'
  params: { githubPrincipalId: githubPrincipalId }
}

module apps 'modules/apps.bicep' = if (deployApps) {
  name: 'apps'
  params: {
    location: location
    environmentName: 'cae-${prefix}'
    webAppName: webAppName
    migrateJobName: migrateJobName
    seedJobName: seedJobName
    image: webImage
    logAnalyticsName: monitoring.outputs.name
    identityId: identity.outputs.id
    identityClientId: identity.outputs.clientId
    identityName: identity.outputs.name
    acrLoginServer: registry.outputs.loginServer
    vaultUri: keyvault.outputs.vaultUri
    pgHost: postgres.outputs.host
    databaseName: postgres.outputs.databaseName
    storageAccountName: storage.outputs.name
    allowedHosts: allowedHosts
  }
}

output webUrl string = apps.?outputs.webUrl ?? ''
output acrName string = registry.outputs.name
output acrLoginServer string = registry.outputs.loginServer
output keyVaultName string = keyvault.outputs.name
output webAppName string = webAppName
output migrateJobName string = migrateJobName
output seedJobName string = seedJobName
output pgHost string = postgres.outputs.host
