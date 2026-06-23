import { reactive } from 'vue'

// Global toast stack. Call toast(message) to show one; it auto-dismisses.
export const toasts = reactive([])
let nextId = 0

export function toast(message, { type = 'error', timeout = 5000 } = {}) {
  const id = ++nextId
  toasts.push({ id, message, type })
  if (timeout) setTimeout(() => dismiss(id), timeout)
}

export function dismiss(id) {
  const i = toasts.findIndex((t) => t.id === id)
  if (i !== -1) toasts.splice(i, 1)
}
