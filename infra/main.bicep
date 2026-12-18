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

@description('Chat model for the main agent: the candidate that passed the evaluation at the lowest cost (eval/choose_model.py, R-04).')
param chatModelName string
param chatModelVersion string
param chatDeploymentName string = 'chat'
param chatCapacity int = 50

@description('Optional cheaper model for scheduled job turns (digest suggestions, alerts). Empty = job turns use the chat model. Only set it to a model that passed the job datasets (R-04).')
param fastModelName string = ''
param fastModelVersion string = ''
param fastDeploymentName string = 'chat-fast'
param fastCapacity int = 50

@description('Published agent version the service pins (scripts/publish_agent.py prints it). Empty = latest.')
param agentVersion string = ''

@description('What the service does when Prompt Shields flags a document: flag (default: mark it and tell the PM), withhold (hide it from the model), or off (FR-PLT-018). A flagged user message always stops the turn.')
@allowed(['flag', 'withhold', 'off'])
param shieldMode string = 'flag'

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


@description('Object ID of the Entra group whose members may start new projects (quickstart §3.5).')
param pmGroupId string = ''

@description('Offer a private project channel on the kickoff form (002). Leave false until the private-channel checks in R-17 pass in your tenant.')
param allowPrivateChannels bool = false

@description('Name of the channel Miles creates in each project team (002).')
param projectChannelName string = 'Delivery'

@description('Prefix of each project team\'s mail alias: <prefix><project id>, e.g. proj-unicorn. The site-grant workflow only grants sites of teams with this prefix.')
param teamAliasPrefix string = 'proj-'

@description('App registration (client) ID of the bot. Empty on the first run: the bot is added on the second run, after quickstart §3.1. The registration has no client secret: it trusts the bot managed identity below (R-18).')
param botAppId string = ''

@description('App Service plan SKU. B1 is enough for the demo; use P0v3 for always-on in production.')
param appServiceSku string = 'B1'

var suffix = uniqueString(resourceGroup().id)
var base = toLower('${namePrefix}-${suffix}')
var hasBot = !empty(botAppId)
var hasFast = !empty(fastModelName)
var jobs = [
  { name: 'intake-poll', frequency: 'Minute', interval: 2 }
  { name: 'planner-sync', frequency: 'Minute', interval: 15 }
  { name: 'ingest', frequency: 'Hour', interval: 1 }
  { name: 'expire', frequency: 'Hour', interval: 1 }
  { name: 'digest', frequency: 'Day', interval: 1 } // the service decides whose digest is due (jobs.digest_due)
]
var jobAudience = 'api://${botAppId}'
// The site-grant workflow grants the bot app (botAppId), so it is added on the second run.
var hasSiteGrant = hasBot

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

// Guardrails on every chat deployment (FR-PLT-018, R-19): Prompt Shields for jailbreaks and
// indirect attacks, plus the default harm filters, all blocking. The service also screens
// untrusted content itself before the model sees it (src/miles_service/guardrails.py).
resource guardrails 'Microsoft.CognitiveServices/accounts/raiPolicies@2025-06-01' = {
  parent: foundry
  name: 'miles-guardrails'
  properties: {
    mode: 'Blocking'
    basePolicyName: 'Microsoft.DefaultV2'
    contentFilters: [
      { name: 'Jailbreak', enabled: true, blocking: true, source: 'Prompt' }
      { name: 'Indirect Attack', enabled: true, blocking: true, source: 'Prompt' } // [VERIFY] R-19
      { name: 'Hate', enabled: true, blocking: true, severityThreshold: 'Medium', source: 'Prompt' }
      { name: 'Sexual', enabled: true, blocking: true, severityThreshold: 'Medium', source: 'Prompt' }
      { name: 'Violence', enabled: true, blocking: true, severityThreshold: 'Medium', source: 'Prompt' }
      { name: 'Selfharm', enabled: true, blocking: true, severityThreshold: 'Medium', source: 'Prompt' }
      { name: 'Hate', enabled: true, blocking: true, severityThreshold: 'Medium', source: 'Completion' }
      { name: 'Sexual', enabled: true, blocking: true, severityThreshold: 'Medium', source: 'Completion' }
      { name: 'Violence', enabled: true, blocking: true, severityThreshold: 'Medium', source: 'Completion' }
      { name: 'Selfharm', enabled: true, blocking: true, severityThreshold: 'Medium', source: 'Completion' }
      { name: 'Protected Material Text', enabled: true, blocking: true, source: 'Completion' }
    ]
  }
}

resource chatDeployment 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = {
  parent: foundry
  name: chatDeploymentName
  sku: { name: 'GlobalStandard', capacity: chatCapacity }
  properties: {
    model: { format: 'OpenAI', name: chatModelName, version: chatModelVersion }
    raiPolicyName: guardrails.name
  }
}

resource fastDeployment 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = if (hasFast) {
  parent: foundry
  name: fastDeploymentName
  sku: { name: 'GlobalStandard', capacity: fastCapacity }
  properties: {
    model: { format: 'OpenAI', name: fastModelName, version: fastModelVersion }
    raiPolicyName: guardrails.name
  }
  dependsOn: [chatDeployment] // deployments on one account must be created one at a time
}

resource embeddingDeployment 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = {
  parent: foundry
  name: embeddingDeploymentName
  sku: { name: 'GlobalStandard', capacity: embeddingCapacity }
  properties: {
    model: { format: 'OpenAI', name: embeddingModelName, version: embeddingModelVersion }
  }
  dependsOn: [chatDeployment, fastDeployment] // deployments on one account must be created one at a time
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

// Agents SDK conversation state (FR-PLT-021): survives restarts and a second instance.
// No account keys: the web app reaches it with its managed identity only.
resource stateStorage 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: take('${namePrefix}st${suffix}', 24)
  location: location
  kind: 'StorageV2'
  sku: { name: 'Standard_LRS' }
  properties: {
    allowSharedKeyAccess: false
    allowBlobPublicAccess: false
    minimumTlsVersion: 'TLS1_2'
    supportsHttpsTrafficOnly: true
  }
}

resource stateBlobs 'Microsoft.Storage/storageAccounts/blobServices@2023-05-01' = {
  parent: stateStorage
  name: 'default'
}

resource stateContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = {
  parent: stateBlobs
  name: 'bot-state'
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

// The bot's credential (R-18): the bot app registration trusts this identity through a federated
// identity credential, so neither Teams nor Graph needs a client secret. deploy.sh adds the
// credential to the app registration on the second run.
resource botIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${base}-bot-id'
  location: location
}

resource web 'Microsoft.Web/sites@2024-04-01' = {
  name: '${base}-app'
  location: location
  kind: 'app,linux'
  identity: {
    type: 'SystemAssigned, UserAssigned'
    userAssignedIdentities: { '${siteGrantCaller.id}': {}, '${botIdentity.id}': {} }
  }
  properties: {
    serverFarmId: plan.id
    httpsOnly: true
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
        { name: 'FOUNDRY_AGENT_VERSION', value: agentVersion }
        { name: 'FOUNDRY_FAST_AGENT_NAME', value: hasFast ? 'miles-fast' : '' }
        { name: 'FOUNDRY_ACCOUNT_ENDPOINT', value: foundry.properties.endpoint }
        { name: 'MILES_SHIELD_MODE', value: shieldMode }
        { name: 'MILES_STATE_STORAGE_URL', value: stateStorage.properties.primaryEndpoints.blob }
        { name: 'FOUNDRY_CHAT_DEPLOYMENT', value: chatDeployment.name }
        { name: 'FOUNDRY_FAST_DEPLOYMENT', value: hasFast ? fastDeploymentName : '' }
        { name: 'FOUNDRY_EMBEDDING_DEPLOYMENT', value: embeddingDeployment.name }
        { name: 'MILES_SQL_SERVER', value: sqlServer.properties.fullyQualifiedDomainName }
        { name: 'MILES_SQL_DATABASE', value: sqlDb.name }
        { name: 'MILES_SEARCH_ENDPOINT', value: 'https://${search.name}.search.windows.net' }
        { name: 'MILES_INTAKE_MAILBOX', value: intakeMailbox }
        { name: 'MILES_PM_GROUP_ID', value: pmGroupId }
        { name: 'MILES_ALLOW_PRIVATE_CHANNELS', value: string(allowPrivateChannels) }
        { name: 'MILES_PROJECT_CHANNEL_NAME', value: projectChannelName }
        { name: 'MILES_TEAM_ALIAS_PREFIX', value: teamAliasPrefix }
        { name: 'MILES_JOB_CALLER_OBJECT_ID', value: schedulerIdentity.properties.principalId }
        { name: 'MILES_JOB_AUDIENCE', value: hasBot ? jobAudience : '' }
        // The site-grant workflow (each new project team's site) and the identity to call it with.
        { name: 'MILES_SITE_GRANT_URL', value: hasSiteGrant ? listCallbackUrl('${siteGrant.id}/triggers/manual', '2019-05-01').basePath : '' }
        { name: 'MILES_SITE_GRANT_CALLER_CLIENT_ID', value: siteGrantCaller.properties.clientId }
        { name: 'APPLICATIONINSIGHTS_CONNECTION_STRING', value: appInsights.properties.ConnectionString }
        // The bot app and the managed identity its federated credential trusts (R-18)
        { name: 'MILES_BOT_APP_ID', value: botAppId }
        { name: 'MILES_BOT_IDENTITY_CLIENT_ID', value: botIdentity.properties.clientId }
        // Microsoft 365 Agents SDK connection (load_configuration_from_env): no secret
        { name: 'CONNECTIONS__SERVICE_CONNECTION__SETTINGS__AUTHTYPE', value: 'FederatedCredentials' }
        { name: 'CONNECTIONS__SERVICE_CONNECTION__SETTINGS__CLIENTID', value: botAppId }
        { name: 'CONNECTIONS__SERVICE_CONNECTION__SETTINGS__TENANTID', value: tenantId }
        { name: 'CONNECTIONS__SERVICE_CONNECTION__SETTINGS__FEDERATEDCLIENTID', value: botIdentity.properties.clientId }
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

// ---------- Site-grant workflow: gives Miles write on a NEW project team's site ----------
// The only identity in this resource group that holds Sites.FullControl.All (granted by the
// admin with Group.Read.All and Channel.ReadBasic.All, quickstart §3.7). Miles itself keeps
// Sites.Selected. Input: a team ID, and a channel ID for a private project channel. It grants
// only if the Miles app owns the team's group, the group's alias starts with teamAliasPrefix
// and the group is less than 2 days old, and it grants 'write' to the Miles app (botAppId)
// only. Callers: the siteGrantCaller identity only. (002 plan, FR-KO-020, CHK-25)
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
              properties: { teamId: { type: 'string' }, channelId: { type: 'string' } }
              required: [ 'teamId' ]
            }
          }
        }
      }
      actions: {
        get_group: {
          type: 'Http'
          inputs: {
            method: 'GET'
            uri: 'https://graph.microsoft.com/v1.0/groups/@{encodeUriComponent(triggerBody()?[\'teamId\'])}?$select=id,mailNickname,createdDateTime'
            authentication: { type: 'ManagedServiceIdentity', audience: 'https://graph.microsoft.com' }
          }
        }
        get_owner_apps: {
          type: 'Http'
          runAfter: { get_group: [ 'Succeeded' ] }
          inputs: {
            method: 'GET'
            uri: 'https://graph.microsoft.com/v1.0/groups/@{encodeUriComponent(triggerBody()?[\'teamId\'])}/owners/microsoft.graph.servicePrincipal?$select=appId'
            authentication: { type: 'ManagedServiceIdentity', audience: 'https://graph.microsoft.com' }
          }
        }
        only_new_miles_teams: {
          type: 'If'
          runAfter: { get_owner_apps: [ 'Succeeded' ] }
          expression: {
            and: [
              { contains: [ '@{string(body(\'get_owner_apps\'))}', botAppId ] }
              { startsWith: [ '@body(\'get_group\')?[\'mailNickname\']', teamAliasPrefix ] }
              { greater: [ '@ticks(body(\'get_group\')?[\'createdDateTime\'])', '@ticks(addDays(utcNow(), -2))' ] }
            ]
          }
          actions: {
            get_team_site: {
              type: 'Http'
              inputs: {
                method: 'GET'
                uri: 'https://graph.microsoft.com/v1.0/groups/@{encodeUriComponent(triggerBody()?[\'teamId\'])}/sites/root?$select=id'
                authentication: { type: 'ManagedServiceIdentity', audience: 'https://graph.microsoft.com' }
              }
            }
            grant_team_site: {
              type: 'Http'
              runAfter: { get_team_site: [ 'Succeeded' ] }
              inputs: {
                method: 'POST'
                uri: 'https://graph.microsoft.com/v1.0/sites/@{body(\'get_team_site\')?[\'id\']}/permissions'
                body: {
                  roles: [ 'write' ]
                  grantedToIdentities: [ { application: { id: botAppId, displayName: 'Miles' } } ]
                }
                authentication: { type: 'ManagedServiceIdentity', audience: 'https://graph.microsoft.com' }
              }
            }
            private_channel_given: {
              type: 'If'
              runAfter: { grant_team_site: [ 'Succeeded' ] }
              expression: {
                and: [ { not: { equals: [ '@coalesce(triggerBody()?[\'channelId\'], \'\')', '' ] } } ]
              }
              actions: {
                get_channel: {
                  type: 'Http'
                  inputs: {
                    method: 'GET'
                    uri: 'https://graph.microsoft.com/v1.0/teams/@{encodeUriComponent(triggerBody()?[\'teamId\'])}/channels/@{encodeUriComponent(triggerBody()?[\'channelId\'])}?$select=id,membershipType'
                    authentication: { type: 'ManagedServiceIdentity', audience: 'https://graph.microsoft.com' }
                  }
                }
                get_channel_folder: {
                  type: 'Http'
                  runAfter: { get_channel: [ 'Succeeded' ] }
                  inputs: {
                    method: 'GET'
                    uri: 'https://graph.microsoft.com/v1.0/teams/@{encodeUriComponent(triggerBody()?[\'teamId\'])}/channels/@{encodeUriComponent(triggerBody()?[\'channelId\'])}/filesFolder'
                    authentication: { type: 'ManagedServiceIdentity', audience: 'https://graph.microsoft.com' }
                  }
                }
                grant_channel_site: {
                  type: 'Http'
                  runAfter: { get_channel_folder: [ 'Succeeded' ] }
                  inputs: {
                    method: 'POST'
                    uri: 'https://graph.microsoft.com/v1.0/sites/@{body(\'get_channel_folder\')?[\'parentReference\']?[\'siteId\']}/permissions'
                    body: {
                      roles: [ 'write' ]
                      grantedToIdentities: [ { application: { id: botAppId, displayName: 'Miles' } } ]
                    }
                    authentication: { type: 'ManagedServiceIdentity', audience: 'https://graph.microsoft.com' }
                  }
                }
              }
              else: { actions: {} }
            }
            granted: {
              type: 'Response'
              runAfter: { private_channel_given: [ 'Succeeded' ] }
              inputs: { statusCode: 200, body: { teamSiteId: '@{body(\'get_team_site\')?[\'id\']}' } }
            }
            site_not_ready: {
              type: 'Response'
              runAfter: { private_channel_given: [ 'Failed' ] }
              inputs: { statusCode: 409, body: { error: 'A site is not ready yet; try again later.' } }
            }
            team_site_not_ready: {
              type: 'Response'
              runAfter: { get_team_site: [ 'Failed' ] }
              inputs: { statusCode: 409, body: { error: 'The team\'s site is not ready yet; try again later.' } }
            }
          }
          else: {
            actions: {
              refused: {
                type: 'Response'
                inputs: { statusCode: 403, body: { error: 'Only new project teams that Miles owns.' } }
              }
            }
          }
        }
        not_found: {
          type: 'Response'
          runAfter: { only_new_miles_teams: [ 'Skipped' ] } // the team or its owners could not be read
          inputs: { statusCode: 403, body: { error: 'Only new project teams that Miles owns.' } }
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
  cognitiveServicesUser: 'a97b65f3-24c7-4388-baec-2e87135dc908' // Prompt Shields (contentsafety) calls
  storageBlobDataContributor: 'ba92f5b4-2d11-453d-a403-e96b0029c9fe' // Agents SDK state
}

resource webState 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: stateStorage
  name: guid(stateStorage.id, web.id, roles.storageBlobDataContributor)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.storageBlobDataContributor)
    principalId: web.identity.principalId
    principalType: 'ServicePrincipal'
  }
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

resource webShields 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: foundry
  name: guid(foundry.id, web.id, roles.cognitiveServicesUser)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.cognitiveServicesUser)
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
output foundryAccountName string = foundry.name
output chatDeploymentName string = chatDeployment.name
output fastDeploymentName string = hasFast ? fastDeploymentName : ''
// For the bot app's federated identity credential (deploy.sh, R-18)
output botIdentityClientId string = botIdentity.properties.clientId
output botIdentityPrincipalId string = botIdentity.properties.principalId
output schedulerPrincipalId string = schedulerIdentity.properties.principalId
output botEnabled bool = hasBot
output siteGrantPrincipalId string = hasSiteGrant ? siteGrant!.identity.principalId : ''
