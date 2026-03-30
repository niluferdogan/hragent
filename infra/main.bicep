// main.bicep — HR Agent Infrastructure
// Deploys: Azure OpenAI, AI Search, Blob Storage, App Service

targetScope = 'subscription'

@minLength(1)
@maxLength(64)
@description('Name of the environment (e.g., dev, staging, prod)')
param environmentName string

@description('Name of the resource group')
param resourceGroupName string = 'rg-${environmentName}'

@minLength(1)
@description('Primary location for all resources')
param location string

@description('Location for Azure OpenAI (must support gpt-4.1, e.g. swedencentral)')
param openAiLocation string = 'swedencentral'

@description('Azure OpenAI model deployment name')
param openAiDeploymentName string = 'gpt-41'

@description('Azure OpenAI model name')
param openAiModelName string = 'gpt-4.1'

@description('Azure OpenAI model version')
param openAiModelVersion string = '2025-04-14'

@description('Search service SKU')
param searchServiceSku string = 'basic'

@description('Microsoft Dataverse environment URL')
param dataverseUrl string = ''

var abbrs = loadJsonContent('abbreviations.json')
var resourceToken = toLower(uniqueString(subscription().id, environmentName, location))
var tags = {
  'azd-env-name': environmentName
}

// Resource Group
resource rg 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: resourceGroupName
  location: location
  tags: tags
}

// Azure OpenAI (deployed to swedencentral where gpt-4.1 is available)
module openAi 'modules/openai.bicep' = {
  name: 'openai'
  scope: rg
  params: {
    name: '${abbrs.cognitiveServicesAccount}${resourceToken}'
    location: openAiLocation
    tags: tags
    deploymentName: openAiDeploymentName
    modelName: openAiModelName
    modelVersion: openAiModelVersion
  }
}

// Azure AI Search
module search 'modules/search.bicep' = {
  name: 'search'
  scope: rg
  params: {
    name: '${abbrs.searchService}${resourceToken}'
    location: location
    tags: tags
    sku: searchServiceSku
  }
}

// Azure Blob Storage
module storage 'modules/storage.bicep' = {
  name: 'storage'
  scope: rg
  params: {
    name: '${abbrs.storageAccount}${resourceToken}'
    location: location
    tags: tags
    containerName: 'hr-docs'
  }
}

// Azure App Service (API host) — also assigns RBAC for managed identity
module appService 'modules/app-service.bicep' = {
  name: 'app-service'
  scope: rg
  params: {
    name: '${abbrs.webSitesAppService}${resourceToken}'
    location: location
    tags: tags
    openAiEndpoint: openAi.outputs.endpoint
    openAiDeployment: openAiDeploymentName
    searchEndpoint: search.outputs.endpoint
    storageAccountUrl: storage.outputs.blobEndpoint
    dataverseUrl: dataverseUrl
    openAiResourceId: openAi.outputs.resourceId
    searchResourceId: search.outputs.resourceId
    storageResourceId: storage.outputs.resourceId
  }
}

// Outputs for azd
output AZURE_RESOURCE_GROUP string = rg.name
output RESOURCE_GROUP_ID string = rg.id
output AZURE_OPENAI_ENDPOINT string = openAi.outputs.endpoint
output AZURE_OPENAI_DEPLOYMENT string = openAiDeploymentName
output AZURE_SEARCH_ENDPOINT string = search.outputs.endpoint
output AZURE_SEARCH_INDEX_NAME string = 'hr-documents'
output AZURE_STORAGE_ACCOUNT_URL string = storage.outputs.blobEndpoint
output AZURE_STORAGE_CONTAINER string = 'hr-docs'
output SERVICE_API_ENDPOINTS string = appService.outputs.url
