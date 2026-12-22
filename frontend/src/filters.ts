export const emptyFilters = () => ({ source: '', folder: '', extensions: '', date_from: '', date_to: '' })

export function extensions(value: string) {
  return value
    .split(',')
    .map((s) => s.trim().replace(/^\./, '').toLowerCase())
    .filter(Boolean)
}

export function toggleExtension(value: string, extension: string) {
  const items = extensions(value)
  return (items.includes(extension) ? items.filter((s) => s !== extension) : [...items, extension]).join(', ')
}
