// Values that identify a person come from environment variables at deploy time (infra/up.sh sets
// them), so nothing personal is committed.
using 'main.bicep'

param location = 'uksouth'
param ownerObjectId = readEnvironmentVariable('OWNER_OBJECT_ID')
param ownerPrincipalName = readEnvironmentVariable('OWNER_PRINCIPAL_NAME')
param budgetEmail = readEnvironmentVariable('BUDGET_EMAIL')
param budgetStartDate = readEnvironmentVariable('BUDGET_START_DATE')
param githubPrincipalId = readEnvironmentVariable('GITHUB_PRINCIPAL_ID', '')
param deployApps = readEnvironmentVariable('DEPLOY_APPS', 'true') == 'true'
param webImage = readEnvironmentVariable('WEB_IMAGE', '')
param allowedHosts = readEnvironmentVariable('ALLOWED_HOSTS_EXTRA', '')
