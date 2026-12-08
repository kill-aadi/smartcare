// Cost guard: email at 80% of actual spend and when the forecast passes 100%.
param amount int
param contactEmail string
@description('First day of a month (yyyy-MM-dd). Fixed once the budget exists: its start date can\'t change')
param startDate string

resource budget 'Microsoft.Consumption/budgets@2026-06-01' = {
  name: 'budget-smartcare-demo'
  properties: {
    category: 'Cost'
    amount: amount
    timeGrain: 'Monthly'
    timePeriod: { startDate: startDate }
    notifications: {
      actual80: {
        enabled: true
        operator: 'GreaterThanOrEqualTo'
        threshold: 80
        thresholdType: 'Actual'
        contactEmails: [contactEmail]
      }
      forecast100: {
        enabled: true
        operator: 'GreaterThanOrEqualTo'
        threshold: 100
        thresholdType: 'Forecasted'
        contactEmails: [contactEmail]
      }
    }
  }
}
