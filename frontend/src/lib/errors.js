// Map an API error to a translated message. `map` is { httpStatus: i18nKey };
// anything unmapped falls back to `fallbackKey`.
//   apiMessage(e, { 403: 'edit.errNoPermission' }, 'plants.createError')
import { i18n } from '@/i18n'

export function apiMessage(e, map = {}, fallbackKey) {
  const key = (e && map[e.status]) || fallbackKey
  return i18n.global.t(key)
}
