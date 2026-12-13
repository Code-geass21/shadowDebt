import api from './api'

export const downloadFile = async (apiPath, filename) => {
  const path = apiPath.startsWith('/api/') ? apiPath.slice(4) : apiPath
  const res = await api.get(path, { responseType: 'blob' })
  const url = window.URL.createObjectURL(res.data)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  window.URL.revokeObjectURL(url)
}

export const exportLoansCSV = () =>
downloadFile('/export/loans/csv', 'loans_export.csv')

export const exportLoanStatement = (loanId, format = 'txt') =>
downloadFile(`/loans/${loanId}/statement/download?format=${format}`, `statement_${loanId}.${format}`)

export const exportPaymentsCSV = (loanId) =>
downloadFile(`/export/loans/${loanId}/payments/csv`, `payments_${loanId}.csv`)

export const runFullBackup = async () => {
  const response = await api.post('/backup/run')
  return response.data
}

export const listBackups = async () => {
  const response = await api.get('/backup/list')
  return response.data
}
