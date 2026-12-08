// Container Apps: the web app (Django API + dashboards) and two manual jobs with the same image.
param location string
param environmentName string
param webAppName string
param migrateJobName string
param seedJobName string
param image string
param logAnalyticsName string
param identityId string
param identityClientId string
param identityName string
param acrLoginServer string
param vaultUri string
param pgHost string
param databaseName string
param storageAccountName string
@description('Extra host names, comma-separated; the app\'s own host is always allowed')
param allowedHosts string = ''

resource law 'Microsoft.OperationalInsights/workspaces@2025-07-01' existing = {
  name: logAnalyticsName
}

resource cae 'Microsoft.App/managedEnvironments@2025-07-01' = {
  name: environmentName
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: law.properties.customerId
        sharedKey: law.listKeys().primarySharedKey
      }
    }
  }
}

var webHost = '${webAppName}.${cae.properties.defaultDomain}'
var hosts = empty(allowedHosts) ? webHost : '${webHost},${allowedHosts}'

var identity = { type: 'UserAssigned', userAssignedIdentities: { '${identityId}': {} } }
var registries = [{ server: acrLoginServer, identity: identityId }]
var secrets = [
  {
    name: 'django-secret-key'
    keyVaultUrl: '${vaultUri}secrets/django-secret-key'
    identity: identityId
  }
]
var env = [
  { name: 'SECRET_KEY', secretRef: 'django-secret-key' }
  { name: 'DEBUG', value: 'false' }
  { name: 'HTTPS', value: 'true' }
  { name: 'ALLOWED_HOSTS', value: hosts }
  { name: 'DB_AUTH', value: 'entra' }
  { name: 'PGHOST', value: pgHost }
  { name: 'PGDATABASE', value: databaseName }
  { name: 'PGUSER', value: identityName }
  { name: 'AZURE_CLIENT_ID', value: identityClientId }
  { name: 'MEDIA_STORAGE', value: 'azure' }
  { name: 'AZURE_STORAGE_ACCOUNT', value: storageAccountName }
  { name: 'STATIC_STORAGE', value: 'manifest' }
]
var resources = { cpu: json('0.5'), memory: '1Gi' }

resource web 'Microsoft.App/containerApps@2025-07-01' = {
  name: webAppName
  location: location
  identity: identity
  properties: {
    managedEnvironmentId: cae.id
    configuration: {
      ingress: { external: true, targetPort: 8000, allowInsecure: false, transport: 'auto' }
      registries: registries
      secrets: secrets
    }
    template: {
      containers: [
        {
          name: 'web'
          image: image
          resources: resources
          env: env
          probes: [
            { type: 'Liveness', httpGet: { path: '/healthz', port: 8000 } }
            { type: 'Readiness', httpGet: { path: '/healthz', port: 8000 } }
          ]
        }
      ]
      scale: { minReplicas: 0, maxReplicas: 2 } // scale to zero: idle costs nothing
    }
  }
}

var jobs = [
  { name: migrateJobName, command: ['python', 'manage.py', 'migrate', '--noinput'] }
  { name: seedJobName, command: ['python', 'manage.py', 'seed_demo'] }
]

resource job 'Microsoft.App/jobs@2025-07-01' = [
  for j in jobs: {
    name: j.name
    location: location
    identity: identity
    properties: {
      environmentId: cae.id
      configuration: {
        triggerType: 'Manual'
        replicaTimeout: 600
        replicaRetryLimit: 0
        manualTriggerConfig: { parallelism: 1, replicaCompletionCount: 1 }
        registries: registries
        secrets: secrets
      }
      template: {
        containers: [
          {
            name: 'job'
            image: image
            command: j.command
            resources: resources
            env: env
          }
        ]
      }
    }
  }
]

output webUrl string = 'https://${web.properties.configuration.ingress.fqdn}'
