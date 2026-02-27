// Azure Incident Response Agent - Infrastructure
// Deploys: Log Analytics + App Insights + (optional) App Service + Container App + Alerts

targetScope = 'resourceGroup'

@description('Location for all resources')
param location string = resourceGroup().location

@description('Unique suffix for resource names')
param uniqueSuffix string = uniqueString(resourceGroup().id)

@description('Environment name')
@allowed(['dev', 'staging', 'prod'])
param environment string = 'dev'

@description('Deploy compute resources (App Service, Container Apps, Alerts). Set false when subscription has no VM quota.')
param deployCompute bool = false

// ============================================================
// Log Analytics Workspace
// ============================================================
resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2022-10-01' = {
  name: 'law-incident-${uniqueSuffix}'
  location: location
  properties: {
    sku: {
      name: 'PerGB2018'
    }
    retentionInDays: 30
    workspaceCapping: {
      dailyQuotaGb: 1 // Stay within free tier
    }
  }
  tags: {
    project: 'azure-incident-agent'
    environment: environment
  }
}

// ============================================================
// Application Insights (workspace-based)
// ============================================================
resource appInsights 'Microsoft.Insights/components@2020-02-02' = {
  name: 'ai-incident-${uniqueSuffix}'
  location: location
  kind: 'web'
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: logAnalytics.id
    RetentionInDays: 30
    IngestionMode: 'LogAnalytics'
  }
  tags: {
    project: 'azure-incident-agent'
    environment: environment
  }
}

// ============================================================
// App Service Plan (for sample app) — only when deployCompute=true
// ============================================================
resource appServicePlan 'Microsoft.Web/serverfarms@2022-09-01' = if (deployCompute) {
  name: 'asp-sample-${uniqueSuffix}'
  location: location
  sku: {
    name: 'B1'
    tier: 'Basic'
  }
  kind: 'linux'
  properties: {
    reserved: true
  }
  tags: {
    project: 'azure-incident-agent'
    environment: environment
  }
}

// ============================================================
// Sample "Break Me" Web App (generates telemetry for the agent)
// ============================================================
resource sampleApp 'Microsoft.Web/sites@2022-09-01' = if (deployCompute) {
  name: 'app-breakme-${uniqueSuffix}'
  location: location
  properties: {
    httpsOnly: true
    serverFarmId: appServicePlan.id
    siteConfig: {
      linuxFxVersion: 'PYTHON|3.11'
      appCommandLine: 'gunicorn -w 2 -b 0.0.0.0:8000 app:app'
      appSettings: [
        {
          name: 'APPLICATIONINSIGHTS_CONNECTION_STRING'
          value: appInsights.properties.ConnectionString
        }
        {
          name: 'WEBSITE_RUN_FROM_PACKAGE'
          value: '0'
        }
      ]
    }
  }
  identity: {
    type: 'SystemAssigned'
  }
  tags: {
    project: 'azure-incident-agent'
    environment: environment
  }
}

// ============================================================
// Container Apps Environment (for the agent)
// ============================================================
resource containerAppEnv 'Microsoft.App/managedEnvironments@2023-05-01' = if (deployCompute) {
  name: 'cae-incident-${uniqueSuffix}'
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logAnalytics.properties.customerId
        sharedKey: logAnalytics.listKeys().primarySharedKey
      }
    }
  }
  tags: {
    project: 'azure-incident-agent'
    environment: environment
  }
}

// ============================================================
// Alert Rules (trigger incidents for the agent to investigate)
// ============================================================

// Alert: HTTP 5xx error rate > 5%
resource alertHttpErrors 'Microsoft.Insights/metricAlerts@2018-03-01' = if (deployCompute) {
  name: 'alert-http-5xx-${uniqueSuffix}'
  location: 'global'
  properties: {
    description: 'Fires when HTTP 5xx error rate exceeds 5%'
    severity: 2
    enabled: true
    scopes: [
      sampleApp.id
    ]
    evaluationFrequency: 'PT5M'
    windowSize: 'PT5M'
    criteria: {
      'odata.type': 'Microsoft.Azure.Monitor.SingleResourceMultipleMetricCriteria'
      allOf: [
        {
          name: 'Http5xxRate'
          metricName: 'Http5xx'
          metricNamespace: 'Microsoft.Web/sites'
          operator: 'GreaterThan'
          threshold: 5
          timeAggregation: 'Total'
          criterionType: 'StaticThresholdCriterion'
        }
      ]
    }
  }
  tags: {
    project: 'azure-incident-agent'
    environment: environment
  }
}

// Alert: High response time > 3 seconds
resource alertLatency 'Microsoft.Insights/metricAlerts@2018-03-01' = if (deployCompute) {
  name: 'alert-latency-${uniqueSuffix}'
  location: 'global'
  properties: {
    description: 'Fires when average response time exceeds 3 seconds'
    severity: 3
    enabled: true
    scopes: [
      sampleApp.id
    ]
    evaluationFrequency: 'PT5M'
    windowSize: 'PT5M'
    criteria: {
      'odata.type': 'Microsoft.Azure.Monitor.SingleResourceMultipleMetricCriteria'
      allOf: [
        {
          name: 'HighLatency'
          metricName: 'HttpResponseTime'
          metricNamespace: 'Microsoft.Web/sites'
          operator: 'GreaterThan'
          threshold: 3
          timeAggregation: 'Average'
          criterionType: 'StaticThresholdCriterion'
        }
      ]
    }
  }
  tags: {
    project: 'azure-incident-agent'
    environment: environment
  }
}

// ============================================================
// Outputs
// ============================================================
output logAnalyticsWorkspaceId string = logAnalytics.properties.customerId
output logAnalyticsResourceId string = logAnalytics.id
output appInsightsConnectionString string = appInsights.properties.ConnectionString
output appInsightsInstrumentationKey string = appInsights.properties.InstrumentationKey
output sampleAppUrl string = deployCompute ? 'https://${sampleApp.properties.defaultHostName}' : 'http://localhost:8000'
output sampleAppName string = deployCompute ? sampleApp.name : 'local-dev'
output containerAppEnvId string = deployCompute ? containerAppEnv.id : 'not-deployed'
