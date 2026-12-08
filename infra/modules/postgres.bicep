// PostgreSQL Flexible Server: B1ms is the size the free account covers for 12 months.
// Entra sign-in only: no database password exists anywhere.
param location string
param name string
param ownerObjectId string
param ownerPrincipalName string
param webPrincipalId string
param webIdentityName string

resource pg 'Microsoft.DBforPostgreSQL/flexibleServers@2025-08-01' = {
  name: name
  location: location
  sku: { name: 'Standard_B1ms', tier: 'Burstable' }
  properties: {
    version: '16'
    storage: { storageSizeGB: 32 }
    authConfig: {
      activeDirectoryAuth: 'Enabled'
      passwordAuth: 'Disabled'
      tenantId: tenant().tenantId
    }
    backup: { backupRetentionDays: 7, geoRedundantBackup: 'Disabled' }
    highAvailability: { mode: 'Disabled' }
  }
}


// Admins: the owner, and the web identity (migrations need DDL; see ADR 0011).
resource ownerAdmin 'Microsoft.DBforPostgreSQL/flexibleServers/administrators@2025-08-01' = {
  parent: pg
  name: ownerObjectId
  properties: {
    principalType: 'User'
    principalName: ownerPrincipalName
    tenantId: tenant().tenantId
  }
}

resource webAdmin 'Microsoft.DBforPostgreSQL/flexibleServers/administrators@2025-08-01' = {
  parent: pg
  name: webPrincipalId
  properties: {
    principalType: 'ServicePrincipal'
    principalName: webIdentityName
    tenantId: tenant().tenantId
  }
  dependsOn: [ownerAdmin] // the server accepts one admin change at a time
}

// Lets Azure-hosted services (Container Apps) connect. Private networking is out of scope for the demo.
resource allowAzure 'Microsoft.DBforPostgreSQL/flexibleServers/firewallRules@2025-08-01' = {
  parent: pg
  name: 'AllowAzureServices'
  properties: { startIpAddress: '0.0.0.0', endIpAddress: '0.0.0.0' }
  dependsOn: [webAdmin]
}

// Last in the chain: the server accepts one child change at a time.
resource db 'Microsoft.DBforPostgreSQL/flexibleServers/databases@2025-08-01' = {
  parent: pg
  name: 'smartcare'
  dependsOn: [allowAzure]
}

output host string = pg.properties.fullyQualifiedDomainName
output databaseName string = db.name
