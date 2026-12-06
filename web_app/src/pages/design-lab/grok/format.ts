/** One number format for a view, so a figure is never shown two ways (#2118). */

export function formatMeasure(value: number, format: string): string {
  if (!Number.isFinite(value)) return '—'
  if (format === 'currency') {
    return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(value)
  }
  if (format === 'percent') {
    return `${new Intl.NumberFormat('en-US', { maximumFractionDigits: 1 }).format(value)}%`
  }
  if (format === 'years') {
    return `${new Intl.NumberFormat('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(value)} years`
  }
  if (format === 'minutes') {
    return `${new Intl.NumberFormat('en-US', { maximumFractionDigits: 1 }).format(value)} minutes`
  }
  if (format === 'ratio') {
    return new Intl.NumberFormat('en-US', { maximumFractionDigits: 3 }).format(value)
  }
  return new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 }).format(value)
}

export function formatCount(value: number): string {
  return new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 }).format(value)
}

export function formatDay(iso: string | null | undefined): string | null {
  if (!iso) return null
  const [year, month, day] = iso.slice(0, 10).split('-').map(Number)
  if (!year || !month || !day) return null
  return new Date(Date.UTC(year, month - 1, day)).toLocaleDateString('en-US', {
    month: 'long',
    day: 'numeric',
    year: 'numeric',
    timeZone: 'UTC',
  })
}

export function ordinal(n: number): string {
  const mod = n % 100
  if (mod >= 11 && mod <= 13) return `${n}th`
  switch (n % 10) {
    case 1:
      return `${n}st`
    case 2:
      return `${n}nd`
    case 3:
      return `${n}rd`
    default:
      return `${n}th`
  }
}

export function formatDelta(value: number, format: string): string {
  const abs = formatMeasure(Math.abs(value), format)
  if (value > 0) return `${abs} higher`
  if (value < 0) return `${abs} lower`
  return 'the same'
}
