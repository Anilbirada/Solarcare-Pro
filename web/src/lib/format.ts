export function formatDateIN(isoDate: string | null | undefined): string {
  if (!isoDate) return '—'
  const parts = isoDate.slice(0, 10).split('-')
  if (parts.length !== 3) return isoDate
  return `${parts[2]}-${parts[1]}-${parts[0]}`
}

export function formatINR(amount: number | string | null | undefined): string {
  const num = Number(amount || 0)
  return `₹${num.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}
