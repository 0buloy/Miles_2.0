// Miles: every Azure resource in ONE resource group (000-platform plan, FR-PLT-014, FR-PLT-017).
// Deploy with infra/deploy.sh. Nothing environment-specific is written anywhere else.
// Tenant-side steps (Graph consent, mailbox, Teams app) are in specs/000-platform/quickstart.md §3.
// Two tenants (R-24): everything here lives in the Azure tenant (the subscription's). Teams,
// Planner, Exchange, SharePoint and the users are in m365TenantId, which may be the same tenant.

targetScope = 'resourceGroup'

@description('Azure region for every resource (R-04: must offer the chosen models).')
param location string = resourceGroup().location

@description('Short lowercase prefix for resource names, e.g. "miles".')
@minLength(3)
@maxLength(12)
param namePrefix string

@description('Entra tenant of Microsoft 365: Teams, Planner, Exchange, SharePoint and the users (R-06, R-24). Default: the same tenant as this subscription.')
param m365TenantId string = subscription().tenantId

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

@description('Entra group that administers Azure SQL (Entra-only auth). A group in the Azure tenant.')
param sqlAdminGroupName string
param sqlAdminGroupObjectId string


@description('Object ID of the Entra group whose members may start new projects (quickstart §3.4). A group in the Microsoft 365 tenant.')
param pmGroupId string = ''

@description('Offer a private project channel on the kickoff form (002). Leave false until the private-channel checks in R-17 pass in your tenant.')
param allowPrivateChannels bool = false

@description('Name of the channel Miles creates in each project team (002).')
param projectChannelName string = 'Delivery'

@description('Prefix of each project team\'s mail alias: <prefix><project id>, e.g. proj-unicorn. The site-grant service only grants sites of teams with this prefix.')
param teamAliasPrefix string = 'proj-'

@description('App registration (client) ID of the bot, in the Azure tenant. scripts/setup_apps.py creates it and fills this in (deploy.sh runs it). No client secret: it trusts the bot managed identity below (R-18).')
param botAppId string = ''

@description('App registration (client) ID of the site-grant service, in the Azure tenant. scripts/setup_apps.py creates it and fills this in. No client secret: it trusts the site-grant managed identity below.')
param siteGrantAppId string = ''

@description('App Service plan SKU. B1 is enough for the demo; use P0v3 in production.')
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
// The Azure tenant: the managed identities, the app registrations (their home) and SQL's admin
// group are here, so their tokens and federated credentials name it (R-24).
var azureTenantId = subscription().tenantId
// The site-grant service grants the bot app (botAppId), so it needs both registrations.
var hasSiteGrant = hasBot && !empty(siteGrantAppId)
var siteGrantAudience = 'api://${siteGrantAppId}'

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

// Azure allows one change at a time on a Foundry account: created side by side, one of them
// fails with RequestConflict. So everything under it is chained with dependsOn: project,
// guardrails, chat, fast, embeddings.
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
  dependsOn: [project] // one change at a time on the account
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
      tenantId: azureTenantId
      principalType: 'Group'
    }
  }
}

resource sqlDb 'Microsoft.Sql/servers/databases@2023-08-01' = {
  parent: sqlServer
  name: 'miles'
  location: location
  // Always on, at a fixed price. Serverless pauses when unused and then makes the first question wait
  // about a minute; with the scheduler polling it would never pause, at over 10 times the price (R-14).
  sku: { name: 'S0', tier: 'Standard' }
  properties: { maxSizeBytes: 268435456000 } // 250 GB, included in the price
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

// The service's identity for calling the site-grant service (002 plan, FR-KO-020). A separate
// user-assigned identity, so the site-grant service can name its only caller.
resource siteGrantCaller 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${base}-sitegrant-caller-id'
  location: location
}

// The site-grant service's own identity. Its app registration (siteGrantAppId) trusts it through
// a federated credential and holds Sites.FullControl.All; only the site-grant web app has it.
resource siteGrantIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${base}-sitegrant-id'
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
      alwaysOn: appServiceSku != 'F1'  // else App Service unloads it after 20 quiet minutes
      ftpsState: 'Disabled'
      minTlsVersion: '1.2'
      appCommandLine: 'python -m miles_service.app'
      appSettings: [
        { name: 'SCM_DO_BUILD_DURING_DEPLOYMENT', value: 'true' }
        { name: 'PYTHONPATH', value: 'src' } // from the app's folder, which is a new one on every start
        { name: 'PORT', value: '8000' }
        { name: 'MILES_M365_TENANT_ID', value: m365TenantId }
        { name: 'MILES_AZURE_TENANT_ID', value: azureTenantId }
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
        // The site-grant service (each new project team's site) and the identity to call it with.
        { name: 'MILES_SITE_GRANT_URL', value: hasSiteGrant ? 'https://${siteGrantWeb!.properties.defaultHostName}/api/grant' : '' }
        { name: 'MILES_SITE_GRANT_AUDIENCE', value: hasSiteGrant ? siteGrantAudience : '' }
        { name: 'MILES_SITE_GRANT_CALLER_CLIENT_ID', value: siteGrantCaller.properties.clientId }
        { name: 'APPLICATIONINSIGHTS_CONNECTION_STRING', value: appInsights.properties.ConnectionString }
        // The bot app and the managed identity its federated credential trusts (R-18)
        { name: 'MILES_BOT_APP_ID', value: botAppId }
        { name: 'MILES_BOT_IDENTITY_CLIENT_ID', value: botIdentity.properties.clientId }
        // Microsoft 365 Agents SDK connection (load_configuration_from_env): no secret. TENANTID is
        // the app registration's home (the Azure tenant); Teams users may be in m365TenantId.
        { name: 'CONNECTIONS__SERVICE_CONNECTION__SETTINGS__AUTHTYPE', value: 'FederatedCredentials' }
        { name: 'CONNECTIONS__SERVICE_CONNECTION__SETTINGS__CLIENTID', value: botAppId }
        { name: 'CONNECTIONS__SERVICE_CONNECTION__SETTINGS__TENANTID', value: azureTenantId }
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
    // The app registration's home tenant. "SingleTenant" is the bot type Teams wants for every new
    // bot; whether other tenants can use it is set by the app's sign-in audience (setup_apps.py, R-24).
    msaAppTenantId: azureTenantId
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
            retryPolicy: { type: 'none' } // the next tick retries; jobs are idempotent
          }
        }
      }
    }
  }
}]

// ---------- Site-grant service: gives Miles write on a NEW project team's site ----------
// A small second web app on the same plan, running the same code (miles_service.site_grant).
// Its identity (siteGrantIdentity) is trusted by the "Miles site grant" app registration, the
// only identity that holds Sites.FullControl.All (with Group.Read.All, Channel.ReadBasic.All and
// Application.Read.All, consented in the Microsoft 365 tenant, quickstart §3). Miles itself
// keeps Sites.Selected. It
// grants only if the Miles app owns the team's group, the alias starts with teamAliasPrefix and
// the group is less than 2 days old, and it grants 'write' to the Miles app (botAppId) only.
// Caller: the siteGrantCaller identity only, with a token from the Azure tenant. It replaces a
// Logic App: a Logic App's managed identity only gets tokens from its own tenant, and Logic Apps
// has no documented way to exchange it for the other tenant's, so it would need a secret
// (R-24). (002 plan, FR-KO-020, CHK-25)
resource siteGrantWeb 'Microsoft.Web/sites@2024-04-01' = if (hasSiteGrant) {
  name: '${base}-sitegrant'
  location: location
  kind: 'app,linux'
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: { '${siteGrantIdentity.id}': {} }
  }
  properties: {
    serverFarmId: plan.id
    httpsOnly: true
    siteConfig: {
      linuxFxVersion: 'PYTHON|3.12'
      alwaysOn: appServiceSku != 'F1'  // else App Service unloads it after 20 quiet minutes
      ftpsState: 'Disabled'
      minTlsVersion: '1.2'
      appCommandLine: 'python -m miles_service.site_grant'
      appSettings: [
        { name: 'SCM_DO_BUILD_DURING_DEPLOYMENT', value: 'true' }
        { name: 'PYTHONPATH', value: 'src' } // from the app's folder, which is a new one on every start
        { name: 'PORT', value: '8000' }
        { name: 'MILES_M365_TENANT_ID', value: m365TenantId }
        { name: 'MILES_AZURE_TENANT_ID', value: azureTenantId }
        { name: 'MILES_SITE_GRANT_APP_ID', value: siteGrantAppId }
        { name: 'MILES_SITE_GRANT_IDENTITY_CLIENT_ID', value: siteGrantIdentity.properties.clientId }
        { name: 'MILES_SITE_GRANT_CALLER_OBJECT_ID', value: siteGrantCaller.properties.principalId }
        { name: 'MILES_BOT_APP_ID', value: botAppId }
        { name: 'MILES_TEAM_ALIAS_PREFIX', value: teamAliasPrefix }
        { name: 'APPLICATIONINSIGHTS_CONNECTION_STRING', value: appInsights.properties.ConnectionString }
      ]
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

// Whoever runs the deploy also publishes the agent (quickstart §5). Being Owner of the
// subscription isn't enough: it gives no access to the agents inside a Foundry project.
resource deployerFoundryUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: foundry
  name: guid(foundry.id, deployer().objectId, roles.azureAiUser)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roles.azureAiUser)
    principalId: deployer().objectId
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
output sqlServerName string = sqlServer.name
output sqlDatabaseName string = sqlDb.name
output searchEndpoint string = 'https://${search.name}.search.windows.net'
output foundryAccountName string = foundry.name
output chatDeploymentName string = chatDeployment.name
output fastDeploymentName string = hasFast ? fastDeploymentName : ''
// For the bot app's federated identity credential (deploy.sh, R-18)
output botIdentityClientId string = botIdentity.properties.clientId
output botIdentityPrincipalId string = botIdentity.properties.principalId
output schedulerPrincipalId string = schedulerIdentity.properties.principalId
output botEnabled bool = hasBot
// For the site-grant app's federated credential (setup_apps.py credentials)
output siteGrantIdentityPrincipalId string = siteGrantIdentity.properties.principalId
output siteGrantWebAppName string = hasSiteGrant ? siteGrantWeb!.name : ''
output azureTenantId string = azureTenantId
output m365TenantId string = m365TenantId
