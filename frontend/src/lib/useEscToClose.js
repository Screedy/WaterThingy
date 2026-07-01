import { onMounted, onUnmounted } from 'vue'

// Calls `onEsc` when Escape is pressed while this component is mounted. Attached to
// `window` (not a DOM element), so it works regardless of what currently has focus —
// mirrors the existing click-outside-closes pattern used for the topbar popups.
export function useEscToClose(onEsc) {
  function onKey(e) {
    if (e.key === 'Escape') onEsc(e)
  }
  onMounted(() => window.addEventListener('keydown', onKey))
  onUnmounted(() => window.removeEventListener('keydown', onKey))
}
