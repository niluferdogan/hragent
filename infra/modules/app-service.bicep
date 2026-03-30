// app-service.bicep — Azure App Service (Linux, Python 3.11) for HR Agent FastAPI

@description('Name of the App Service')
param name string

@description('Azure region for deployment')
param location string

@description('Resource tags')
param tags object = {}

@description('Azure OpenAI endpoint')
param openAiEndpoint string

@description('Azure OpenAI resource ID (for RBAC)')
param openAiResourceId string

@description('Azure OpenAI deployment name')
param openAiDeployment string = 'gpt-41'

@description('Azure AI Search endpoint')
param searchEndpoint string

@description('Azure AI Search resource ID (for RBAC)')
param searchResourceId string

@description('Azure Blob Storage account URL')
param storageAccountUrl string

@description('Azure Blob Storage resource ID (for RBAC)')
param storageResourceId string

@description('Microsoft Dataverse environment URL')
param dataverseUrl string = ''

// Role definition IDs (built-in)
var cognitiveServicesOpenAIUserRoleId = '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd'
var searchIndexDataContributorRoleId  = '8ebe5a00-799e-43f5-93ac-243d3dce84a7'
var storageBlobDataReaderRoleId       = '2a2b9908-6ea1-4ae2-8e65-a410df84e7d1'

// App Service Plan — B1 is the minimum paid tier that supports always-on
resource appServicePlan 'Microsoft.Web/serverfarms@2024-04-01' = {
  name: '${name}-plan'
  location: location
  tags: tags
  kind: 'linux'
  sku: {
    name: 'B1'
    tier: 'Basic'
  }
  properties: {
    reserved: true // Required for Linux
  }
}

// App Service — Python 3.11 on Linux
resource appService 'Microsoft.Web/sites@2024-04-01' = {
  name: name
  location: location
  tags: union(tags, { 'azd-service-name': 'api' })
  kind: 'app,linux'
  identity: {
    type: 'SystemAssigned' // Managed Identity for keyless Azure auth
  }
  properties: {
    serverFarmId: appServicePlan.id
    httpsOnly: true
    siteConfig: {
      linuxFxVersion: 'PYTHON|3.10'
      appCommandLine: 'gunicorn -w 2 -k uvicorn.workers.UvicornWorker src.api.main:app --bind 0.0.0.0:8000 --timeout 120'
      alwaysOn: true
      ftpsState: 'Disabled'
      minTlsVersion: '1.2'
      http20Enabled: true
      healthCheckPath: '/api/health'
      cors: {
        allowedOrigins: [ '*' ]
        supportCredentials: false
      }
      appSettings: [
        { name: 'AZURE_OPENAI_ENDPOINT',     value: openAiEndpoint }
        { name: 'AZURE_OPENAI_DEPLOYMENT',   value: openAiDeployment }
        { name: 'AZURE_OPENAI_API_VERSION',  value: '2024-12-01-preview' }
        { name: 'AZURE_SEARCH_ENDPOINT',     value: searchEndpoint }
        { name: 'AZURE_SEARCH_INDEX_NAME',   value: 'hr-documents' }
        { name: 'AZURE_STORAGE_ACCOUNT_URL', value: storageAccountUrl }
        { name: 'AZURE_STORAGE_CONTAINER',   value: 'hr-docs' }
        { name: 'DATAVERSE_URL',             value: dataverseUrl }
        { name: 'SCM_DO_BUILD_DURING_DEPLOYMENT', value: 'true' }
        { name: 'ENVIRONMENT',               value: 'production' }
        { name: 'LOG_LEVEL',                 value: 'INFO' }
      ]
    }
  }
}

// RBAC: Managed Identity → Azure OpenAI (Cognitive Services OpenAI User)
resource openAiRoleAssignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(openAiResourceId, appService.id, cognitiveServicesOpenAIUserRoleId)
  scope: resourceGroup()
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', cognitiveServicesOpenAIUserRoleId)
    principalId: appService.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

// RBAC: Managed Identity → AI Search (Search Index Data Contributor)
resource searchRoleAssignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(searchResourceId, appService.id, searchIndexDataContributorRoleId)
  scope: resourceGroup()
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', searchIndexDataContributorRoleId)
    principalId: appService.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

// RBAC: Managed Identity → Blob Storage (Storage Blob Data Reader)
resource storageRoleAssignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(storageResourceId, appService.id, storageBlobDataReaderRoleId)
  scope: resourceGroup()
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', storageBlobDataReaderRoleId)
    principalId: appService.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

// Outputs
output appServiceName string = appService.name
output url string = 'https://${appService.properties.defaultHostName}'
output principalId string = appService.identity.principalId
