// Miles: every Azure resource in ONE resource group (000-platform plan, FR-PLT-014, FR-PLT-017).
// Deploy with infra/deploy.sh. Nothing environment-specific is written anywhere else.
// Tenant-side steps (Graph consent, mailbox, Teams app) are in specs/000-platform/quickstart.md §3.

targetScope = 'resourceGroup'

@description('Azure region for every resource (R-04: must offer the chosen models).')
param location string = resourceGroup().location

@description('Short lowercase prefix for resource names, e.g. "miles".')
@minLength(3)
@maxLength(12)
param namePrefix string

@description('Entra tenant that holds the Teams/M365 data (R-06).')
param tenantId string = subscription().tenantId

@description('Chat model, e.g. gpt-4.1 (R-04).')
param chatModelName string
param chatModelVersion string
param chatDeploymentName string = 'chat'
param chatCapacity int = 50

@description('Embedding model for Azure AI Search vectors.')
param embeddingModelName string = 'text-embedding-3-large'
param embeddingModelVersion string = '1'
param embeddingDeploymentName string = 'embed'
param embeddingCapacity int = 50

@description('Shared intake mailbox, e.g. miles-intake@contoso.com (R-03).')
param intakeMailbox string

@description('Entra group that administers Azure SQL (Entra-only auth).')
param sqlAdminGroupName string
param sqlAdminGroupObjectId string

@description('ID of the delivery Team where Miles creates one channel per project (quickstart §3.5). Empty until the Team exists.')
param deliveryTeamId string = ''

@description('Object ID of the Entra group whose members may start new projects (quickstart §3.5).')
param pmGroupId string = ''

@description('Channel type the kickoff form offers first (002). Use standard if private channels are not set up (quickstart §3.7).')
@allowed([ 'private', 'standard' ])
param defaultChannelType string = 'private'

@description('App registration (client) ID of the bot. Empty on the first run: the bot and its secret are added on the second run, after quickstart §3.1.')
param botAppId string = ''

@description('App Service plan SKU. B1 is enough for the demo; use P0v3 for always-on in production.')
param appServiceSku string = 'B1'

var suffix = uniqueString(resourceGroup().id)
var base = toLower('${namePrefix}-${suffix}')
var hasBot = !empty(botAppId)
var jobs = [
  { name: 'intake-poll', frequency: 'Minute', interval: 2 }
  { name: 'planner-sync', frequency: 'Minute', interval: 15 }
  { name: 'ingest', frequency: 'Hour', interval: 1 }
  { name: 'expire', frequency: 'Hour', interval: 1 }
  { name: 'digest', frequency: 'Day', interval: 1 } // the service decides whose digest is due (jobs.digest_due)
]
var jobAudience = 'api://${botAppId}'
// The site-grant workflow needs the delivery Team (its channels) and the bot app (the grantee).
var hasSiteGrant = hasBot && !empty(deliveryTeamId)

// ---------- Monitoring ----------
resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: '${base}-logs'
  location: location
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
  }
}

resource appInsights 'Microsoft.Insights/components@2020-02-02' = {
  name: '${base}-ai'
  location: location
  kind: 'web'
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: logs.id
  }
}

// ---------- Foundry (account + project + model deployments) ----------
resource foundry 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  name: '${base}-foundry'
  location: location
  kind: 'AIServices'
  sku: { name: 'S0' }
  identity: { type: 'SystemAssigned' }
  properties: {
    customSubDomainName: '${base}-foundry'
    allowProjectManagement: true
    disableLocalAuth: true
    publicNetworkAccess: 'Enabled'
  }
}

resource project 'Microsoft.CognitiveServices/accounts/projects@2025-06-01' = {
  parent: foundry
  name: 'miles'
  location: location
  identity: { type: 'SystemAssigned' }
  properties: {
    displayName: 'Miles'
    description: 'Project delivery agent: keeps the why behind Planner tasks.'
  }
}

resource chatDeployment 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = {
  parent: foundry
  name: chatDeploymentName
  sku: { name: 'GlobalStandard', capacity: chatCapacity }
  properties: {
    model: { format: 'OpenAI', name: chatModelName, version: chatModelVersion }
  }
}

resource embeddingDeployment 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = {
  parent: foundry
  name: embeddingDeploymentName
  sku: { name: 'GlobalStandard', capacity: embeddingCapacity }
  properties: {
    model: { format: 'OpenAI', name: embeddingModelName, version: embeddingModelVersion }
  }
  dependsOn: [chatDeployment] // deployments on one account must be created one at a time
}

// ---------- Data ----------
resource search 'Microsoft.Search/searchServices@2024-06-01-preview' = {
  name: '${base}-search'
  location: location
  sku: { name: 'basic' }
  properties: {
    replicaCount: 1
    partitionCount: 1
    authOptions: null
    disableLocalAuth: true
    semanticSearch: 'free'
  }
}

resource sqlServer 'Microsoft.Sql/servers@2023-08-01' = {
  name: '${base}-sql'
  location: location
  properties: {
    minimalTlsVersion: '1.2'
    administrators: {
      administratorType: 'ActiveDirectory'
      azureADOnlyAuthentication: true
      login: sqlAdminGroupName
      sid: sqlAdminGroupObjectId
      tenantId: tenantId
      principalType: 'Group'
    }
  }
}

resource sqlDb 'Microsoft.Sql/servers/databases@2023-08-01' = {
  parent: sqlServer
  name: 'miles'
  location: location
  sku: { name: 'GP_S_Gen5_1', tier: 'GeneralPurpose' }
  properties: {
    autoPauseDelay: 60
    minCapacity: json('0.5')
  }
}

resource sqlAllowAzure 'Microsoft.Sql/servers/firewallRules@2023-08-01' = {
  parent: sqlServer
  name: 'AllowAzureServices'
  properties: { startIpAddress: '0.0.0.0', endIpAddress: '0.0.0.0' }
}

resource vault 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: take('${namePrefix}kv${suffix}', 24)
  location: location
  properties: {
    tenantId: subscription().tenantId
    sku: { family: 'A', name: 'standard' }
    enableRbacAuthorization: true
    enableSoftDelete: true
    softDeleteRetentionInDays: 7
  }
}

// ---------- Miles service ----------
resource plan 'Microsoft.Web/serverfarms@2024-04-01' = {
  name: '${base}-plan'
  location: location
  kind: 'linux'
  sku: { name: appServiceSku }
  properties: { reserved: true }
}

// One identity for every scheduler workflow: the service accepts /api/jobs/* only from it (CHK-10).
resource schedulerIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${base}-scheduler-id'
  location: location
}

// The service's identity for calling the site-grant workflow (002 plan, FR-KO-020). A separate
// user-assigned identity, so the workflow can name its caller without a dependency cycle.
resource siteGrantCaller 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${base}-sitegrant-caller-id'
  location: location
}

resource web 'Microsoft.Web/sites@2024-04-01' = {
  name: '${base}-app'
  location: location
  kind: 'app,linux'
  identity: {
    type: 'SystemAssigned, UserAssigned'
    userAssignedIdentities: { '${siteGrantCaller.id}': {} }
  }
  properties: {
    serverFarmId: plan.id
    httpsOnly: true
    keyVaultReferenceIdentity: 'SystemAssigned'
    siteConfig: {
      linuxFxVersion: 'PYTHON|3.12'
      alwaysOn: appServiceSku != 'B1' && appServiceSku != 'F1'
      ftpsState: 'Disabled'
      minTlsVersion: '1.2'
      appCommandLine: 'python -m miles_service.app'
      appSettings: [
        { name: 'SCM_DO_BUILD_DURING_DEPLOYMENT', value: 'true' }
        { name: 'PYTHONPATH', value: '/home/site/wwwroot/src' }
        { name: 'PORT', value: '8000' }
        { name: 'MILES_TENANT_ID', value: tenantId }
        { name: 'FOUNDRY_PROJECT_ENDPOINT', value: 'https://${foundry.properties.customSubDomainName}.services.ai.azure.com/api/projects/${project.name}' }
        { name: 'FOUNDRY_AGENT_NAME', value: 'miles' }
        { name: 'FOUNDRY_CHAT_DEPLOYMENT', value: chatDeployment.name }
        { name: 'FOUNDRY_EMBEDDING_DEPLOYMENT', value: embeddingDeployment.name }
        { name: 'MILES_SQL_SERVER', value: sqlServer.properties.fullyQualifiedDomainName }
        { name: 'MILES_SQL_DATABASE', value: sqlDb.name }
        { name: 'MILES_SEARCH_ENDPOINT', value: 'https://${search.name}.search.windows.net' }
        { name: 'MILES_INTAKE_MAILBOX', value: intakeMailbox }
        { name: 'MILES_DELIVERY_TEAM_ID', value: deliveryTeamId }
        { name: 'MILES_PM_GROUP_ID', value: pmGroupId }
        { name: 'MILES_DEFAULT_CHANNEL_TYPE', value: defaultChannelType }
        { name: 'MILES_JOB_CALLER_OBJECT_ID', value: schedulerIdentity.properties.principalId }
        { name: 'MILES_JOB_AUDIENCE', value: hasBot ? jobAudience : '' }
        // Private project channels: the URL of the site-grant workflow and the identity to call it with.
        { name: 'MILES_SITE_GRANT_URL', value: hasSiteGrant ? listCallbackUrl('${siteGrant.id}/triggers/manual', '2019-05-01').basePath : '' }
        { name: 'MILES_SITE_GRANT_CALLER_CLIENT_ID', value: siteGrantCaller.properties.clientId }
        { name: 'APPLICATIONINSIGHTS_CONNECTION_STRING', value: appInsights.properties.ConnectionString }
        // Microsoft 365 Agents SDK connection (load_configuration_from_env)
        { name: 'CONNECTIONS__SERVICE_CONNECTION__SETTINGS__AUTHTYPE', value: 'ClientSecret' }
        { name: 'CONNECTIONS__SERVICE_CONNECTION__SETTINGS__CLIENTID', value: botAppId }
        { name: 'CONNECTIONS__SERVICE_CONNECTION__SETTINGS__TENANTID', value: tenantId }
        { name: 'CONNECTIONS__SERVICE_CONNECTION__SETTINGS__CLIENTSECRET', value: '@Microsoft.KeyVault(VaultName=${vault.name};SecretName=bot-client-secret)' }
      ]
    }
  }
}

// ---------- Bot registration (second run, once the app registration exists) ----------
resource bot 'Microsoft.BotService/botServices@2022-09-15' = if (hasBot) {
  name: '${base}-bot'
  location: 'global'
  kind: 'azurebot'
  sku: { name: 'S1' }
  properties: {
    displayName: 'Miles'
    endpoint: 'https://${web.properties.defaultHostName}/api/messages'
    msaAppId: botAppId
    msaAppTenantId: tenantId
    msaAppType: 'SingleTenant'
    disableLocalAuth: true
  }
}

resource botTeams 'Microsoft.BotService/botServices/channels@2022-09-15' = if (hasBot) {
  parent: bot
  name: 'MsTeamsChannel'
  location: 'global'
  properties: {
    channelName: 'MsTeamsChannel'
    properties: { isEnabled: true }
  }
}

// ---------- Scheduler: one Logic App per job, each only calls POST /api/jobs/{name} ----------
// Logic Apps here hold no connections and read no data (CONCEPT-REVIEW: scheduler only).
resource schedulers 'Microsoft.Logic/workflows@2019-05-01' = [for job in jobs: if (hasBot) {
  name: '${base}-job-${job.name}'
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: { '${schedulerIdentity.id}': {} }
  }
  properties: {
    state: 'Enabled'
    definition: {
      '$schema': 'https://schema.management.azure.com/providers/Microsoft.Logic/schemas/2016-06-01/workflowdefinition.json#'
      contentVersion: '1.0.0.0'
      triggers: {
        schedule: {
          type: 'Recurrence'
          recurrence: { frequency: job.frequency, interval: job.interval }
        }
      }
      actions: {
        run_job: {
          type: 'Http'
          inputs: {
            method: 'POST'
            uri: 'https://${web.properties.defaultHostName}/api/jobs/${job.name}'
            authentication: {
              type: 'ManagedServiceIdentity'
              identity: schedulerIdentity.id
              audience: jobAudience
            }
          }
          retryPolicy: { type: 'none' } // the next tick retries; jobs are idempotent
        }
      }
    }
  }
}]

// ---------- Site-grant workflow: gives Miles write on ONE private channel's own site ----------
// The only identity in this resource group that holds Sites.FullControl.All (granted by the
// admin, quickstart §3.7). Miles itself keeps Sites.Selected. Input: a channel ID only. The
// workflow checks the channel is a private channel of the delivery Team, finds its site and
// grants 'write' to the Miles app (botAppId) only. Callers: the siteGrantCaller identity only.
resource siteGrant 'Microsoft.Logic/workflows@2019-05-01' = if (hasSiteGrant) {
  name: '${base}-site-grant'
  location: location
  identity: { type: 'SystemAssigned' }
  properties: {
    state: 'Enabled'
    accessControl: {
      triggers: {
        openAuthenticationPolicies: {
          policies: {
            milesService: {
              type: 'AAD'
              claims: [
                { name: 'iss', value: '${environment().authentication.loginEndpoint}${tenantId}/' }
                { name: 'aud', value: jobAudience }
                { name: 'oid', value: siteGrantCaller.properties.principalId } // [VERIFY] R-17, CHK-25
              ]
            }
          }
        }
      }
    }
    definition: {
      '$schema': 'https://schema.management.azure.com/providers/Microsoft.Logic/schemas/2016-06-01/workflowdefinition.json#'
      contentVersion: '1.0.0.0'
      triggers: {
        manual: {
          type: 'Request'
          kind: 'Http'
          inputs: {
            method: 'POST'
            schema: {
              type: 'object'
              properties: { channelId: { type: 'string' } }
              required: [ 'channelId' ]
            }
          }
        }
      }
      actions: {
        get_channel: {
          type: 'Http'
          inputs: {
            method: 'GET'
            uri: 'https://graph.microsoft.com/v1.0/teams/${deliveryTeamId}/channels/@{encodeUriComponent(triggerBody()?[\'channelId\'])}'
            authentication: { type: 'ManagedServiceIdentity', audience: 'https://graph.microsoft.com' }
          }
        }
        only_private_channels: {
          type: 'If'
          runAfter: { get_channel: [ 'Succeeded' ] }
          expression: {
            and: [ { equals: [ '@body(\'get_channel\')?[\'membershipType\']', 'private' ] } ]
          }
          actions: {
            get_files_folder: {
              type: 'Http'
              inputs: {
                method: 'GET'
                uri: 'https://graph.microsoft.com/v1.0/teams/${deliveryTeamId}/channels/@{encodeUriComponent(triggerBody()?[\'channelId\'])}/filesFolder'
                authentication: { type: 'ManagedServiceIdentity', audience: 'https://graph.microsoft.com' }
              }
            }
            grant_miles_write: {
              type: 'Http'
              runAfter: { get_files_folder: [ 'Succeeded' ] }
              inputs: {
                method: 'POST'
                uri: 'https://graph.microsoft.com/v1.0/sites/@{body(\'get_files_folder\')?[\'parentReference\']?[\'siteId\']}/permissions'
                body: {
                  roles: [ 'write' ]
                  grantedToIdentities: [ { application: { id: botAppId, displayName: 'Miles' } } ]
                }
                authentication: { type: 'ManagedServiceIdentity', audience: 'https://graph.microsoft.com' }
              }
            }
            granted: {
              type: 'Response'
              runAfter: { grant_miles_write: [ 'Succeeded' ] }
              inputs: {
                statusCode: 200
                body: { siteId: '@{body(\'get_files_folder\')?[\'parentReference\']?[\'siteId\']}' }
              }
            }
            site_not_ready: {
              type: 'Response'
              runAfter: { get_files_folder: [ 'Failed' ] }
              inputs: { statusCode: 409, body: { error: 'The channel\'s site is not ready yet; try again later.' } }
            }
          }
          else: {
            actions: {
              refused: {
                type: 'Response'
                inputs: { statusCode: 403, body: { error: 'Only private channels of the delivery team.' } }
              }
            }
          }
        }
        not_in_delivery_team: {
          type: 'Response'
          runAfter: { get_channel: [ 'Failed' ] }
          inputs: { statusCode: 403, body: { error: 'Only private channels of the delivery team.' } }
        }
      }
    }
  }
}

// ---------- Role assignments for the service's managed identity ----------
var roles = {
  azureAiUser: '53ca6127-db72-4b80-b1b0-d745d6d5456d'
  cognitiveServicesOpenAiUser: '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd'
  searchIndexDataContributor: '8ebe5a00-799e-43f5-93ac-243d3dce84a7'
  searchServiceContributor: '7ca78c08-252a-4471-8644-bb5ff32d4ba0'
  keyVaultSecretsUser: '4633458b-17de-408a-b874-0445c86b69e6'
}

resource webFoundryUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: foundry
  name: guid(foundry.id, web.id, roles.azureAiUser)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.azureAiUser)
    principalId: web.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

resource webOpenAiUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: foundry
  name: guid(foundry.id, web.id, roles.cognitiveServicesOpenAiUser)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.cognitiveServicesOpenAiUser)
    principalId: web.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

resource webSearchData 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: search
  name: guid(search.id, web.id, roles.searchIndexDataContributor)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.searchIndexDataContributor)
    principalId: web.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

resource webSearchService 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: search
  name: guid(search.id, web.id, roles.searchServiceContributor)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.searchServiceContributor)
    principalId: web.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

resource webVault 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: vault
  name: guid(vault.id, web.id, roles.keyVaultSecretsUser)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.keyVaultSecretsUser)
    principalId: web.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

output webAppName string = web.name
output webAppHostName string = web.properties.defaultHostName
output webAppPrincipalId string = web.identity.principalId
output foundryProjectEndpoint string = 'https://${foundry.properties.customSubDomainName}.services.ai.azure.com/api/projects/${project.name}'
output sqlServerFqdn string = sqlServer.properties.fullyQualifiedDomainName
output searchEndpoint string = 'https://${search.name}.search.windows.net'
output keyVaultName string = vault.name
output schedulerPrincipalId string = schedulerIdentity.properties.principalId
output botEnabled bool = hasBot
output siteGrantPrincipalId string = hasSiteGrant ? siteGrant!.identity.principalId : ''
