import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { api } from '@/lib/api'

// Single source of truth for "which garden is active" + the caller's role in it, shared by
// AppLayout (switcher/weather) and the domain views (Plants/Pots/Soil), which gate their
// write UI (add/edit/manage buttons) on `canWrite`. Backed by localStorage so a reload keeps
// the selection (lib/api.js reads the same key to set X-Garden-Id on every request).
export const useGardenStore = defineStore('garden', () => {
  const gardens = ref([])
  const loaded = ref(false) // true once the list has been fetched, so "none" is not a failed request
  const activeId = ref(localStorage.getItem('wt-garden') || '')
  const activeGarden = computed(() => gardens.value.find((g) => g.id === activeId.value) || gardens.value[0] || null)
  // viewer = read-only; editor/owner may write. Mirrors the backend's require_garden_writer,
  // which checks garden_member.role only — being an app admin does NOT grant domain-write
  // access by itself (it only gates garden *administration*: delete garden, members, invites).
  const canWrite = computed(() => activeGarden.value?.my_role !== 'viewer')

  async function load() {
    try {
      gardens.value = await api.get('/gardens')
      loaded.value = true
      if (!activeGarden.value && gardens.value[0]) activeId.value = gardens.value[0].id
    } catch { /* keep what we had; the pages show their own errors */ }
  }
  function select(id) {
    activeId.value = id
    localStorage.setItem('wt-garden', id)
  }

  return { gardens, loaded, activeId, activeGarden, canWrite, load, select }
})
