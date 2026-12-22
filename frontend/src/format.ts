/** Format sizes without hiding the unit of measurement. */
export function formatSize(bytes: number, locale: string): string {
  if (bytes < 1024) return `${bytes} B`
  const units = ['KiB', 'MiB', 'GiB', 'TiB']
  let value = bytes
  let unit = 0
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024
    unit++
  }
  return `${value.toLocaleString(locale, { maximumFractionDigits: 1 })} ${units[unit]}`
}

/** Interpret SQLite's UTC timestamps consistently across the interface. */
export function formatTimestamp(value: string | null, locale: string): string {
  if (!value) return ''
  const date = new Date(value.replace(' ', 'T') + 'Z')
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString(locale, { dateStyle: 'short', timeStyle: 'short' })
}

export const displayPath = (p: string) => (p === '.' ? '/' : `/${p}`)
