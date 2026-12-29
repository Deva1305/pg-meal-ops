export function dateInputValue(value) {
  if (!value) return ''
  const parsed = new Date(value)
  if (Number.isNaN(parsed.getTime())) return String(value).slice(0, 10)
  return `${parsed.getUTCFullYear()}-${String(parsed.getUTCMonth() + 1).padStart(2, '0')}-${String(parsed.getUTCDate()).padStart(2, '0')}`
}

export function formatDateLabel(value, options = { day: 'numeric', month: 'short', year: 'numeric' }) {
  const normalized = dateInputValue(value)
  return normalized ? new Date(`${normalized}T00:00:00`).toLocaleDateString('en-IN', options) : '—'
}
