// Shared formatting helpers. Use the global i18n instance so these work outside
// component setup (mirrors how src/stores/auth.js uses i18n.global for login errors).
import { i18n } from '@/i18n'

const g = () => i18n.global

// Prettify a raw enum/string value: "full_sun" -> "Full sun".
export function pretty(v) {
  return typeof v === 'string' ? v.replace(/_/g, ' ').replace(/^\w/, (c) => c.toUpperCase()) : v
}

// Translate a fixed enum value (e.g. 'full_sun'); falls back to prettified English.
export function tEnum(group, value) {
  if (!value) return ''
  const key = `enum.${group}.${value}`
  return g().te(key) ? g().t(key) : pretty(value)
}

// Pot material. Stored as free text (older rows vary in case and separator), so look the name up loosely.
export const materialName = (m) => (m ? tEnum('material', m.toLowerCase().replace(/ /g, '_')) : '')

// Avatar initials: single-word name -> first letter ("Admin" -> "A");
// multi-word -> first + last word initials ("John Doe" -> "JD").
export function initials(name) {
  const parts = (name || '').trim().split(/\s+/).filter(Boolean)
  if (!parts.length) return '?'
  if (parts.length === 1) return parts[0][0].toUpperCase()
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase()
}

// Map a health_status to a CSS modifier class for the condition badge.
export function healthClass(h) {
  if (h === 'excellent' || h === 'good') return 'ok'
  if (h === 'stressed' || h === 'unknown') return 'warn'
  return 'bad' // sick/dying/dead
}

const loc = () => g().locale.value

// The local calendar day as YYYY-MM-DD (the Swedish date format), not the UTC one.
export const today = () => new Date().toLocaleDateString('sv-SE')
// Dates without a time parse as UTC midnight, so format them in UTC too.
export const fmtDay = (d) => (d ? new Date(d).toLocaleDateString(loc(), { day: 'numeric', month: 'short', timeZone: 'UTC' }) : '—')
export const fmtMonth = (d) => new Date(d).toLocaleDateString(loc(), { month: 'short', timeZone: 'UTC' })
export function fmtHarvest(a, b) {
  if (!a && !b) return '—'
  if (a && b) return `${fmtMonth(a)} – ${fmtMonth(b)}`
  return fmtMonth(a || b)
}
