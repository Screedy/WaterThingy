<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { storeToRefs } from 'pinia'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { api } from '@/lib/api'
import { toast } from '@/lib/toast'
import { tEnum, materialName, pretty, fmtDay, fmtHarvest, today } from '@/lib/format'
import { apiMessage } from '@/lib/errors'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import HealthBadge from '@/components/HealthBadge.vue'
import NotesBox from '@/components/NotesBox.vue'
import { useGardenStore } from '@/stores/garden'
import { useEscToClose } from '@/lib/useEscToClose'

const { t } = useI18n()
const { canWrite } = storeToRefs(useGardenStore())
const route = useRoute()
const router = useRouter()

// Close the topmost open popup first, mirroring each one's own click-outside guard
// (don't close mid-save). showConfirm is its own ConfirmDialog (handles its own Escape) —
// skip while it's open so Escape doesn't also close showEdit underneath it.
useEscToClose(() => {
  if (showConfirm.value || showPlantDelete.value) return
  if (showPlantEdit.value) { if (!plantSaving.value) showPlantEdit.value = false; return }
  if (showPlant.value) { showPlant.value = false; return }
  if (showImport.value) { closeImport(); return }
  if (showEdit.value) { if (!saving.value) showEdit.value = false; return }
  if (showAdd.value) { if (!adding.value) showAdd.value = false; return }
})

const species = ref([])
const counts = ref({}) // species_id -> total plants (sum of instance quantity)
const plantsError = ref('')
const plants = ref([]) // PlantInstance list (the "My plants" section)
const containers = ref([]) // pots, for the add-plant pot picker
const selectedId = ref(null)
const detail = ref(null)
const detailError = ref('')
const loading = ref(true)
const error = ref('')

// local filter
const q = ref('')
const filtered = computed(() => {
  const s = q.value.trim().toLowerCase()
  if (!s) return species.value
  return species.value.filter((x) =>
    `${x.common_name} ${x.latin_name || ''}`.toLowerCase().includes(s),
  )
})

const selectedCount = computed(() => (selectedId.value ? counts.value[selectedId.value] || 0 : 0))

// pagination — 3×4 grid
const PAGE_SIZE = 12
const page = ref(0)
const pageCount = computed(() => Math.max(1, Math.ceil(filtered.value.length / PAGE_SIZE)))
const paged = computed(() => filtered.value.slice(page.value * PAGE_SIZE, (page.value + 1) * PAGE_SIZE))
watch(q, () => { page.value = 0 })
watch(pageCount, (n) => { if (page.value >= n) page.value = n - 1 })

// trefle_ids already in the library (to block re-importing duplicates)
const importedTrefleIds = computed(() => new Set(species.value.map((s) => s.trefle_id).filter((x) => x != null)))
const isImported = (r) => importedTrefleIds.value.has(r.trefle_id)

// Trefle import modal
const showImport = ref(false)
const trefleQ = ref('')
const trefleResults = ref([])
const trefleMsg = ref('')
const trefleBusy = ref(false)
const selectedResult = ref(null)
const preview = ref(null)
const previewLoading = ref(false)
const importing = ref(false)

onMounted(() => {
  loadSpecies()
  loadPlants()
  openFromQuery()
})

// Deep-link from the top-bar search: /plants?open=<plant-id> opens that plant's popup.
// Called from onMounted (fresh navigation) AND the watcher (already on this page, e.g.
// searching again without leaving) — mirrors the same pattern in Pots/SoilMixes.
watch(() => route.query.open, (id) => { if (id) openFromQuery() })

function openFromQuery() {
  const id = route.query.open
  if (!id) return
  openPlant(id) // fetches the plant directly, doesn't need to wait on loadPlants()
  const { open, ...rest } = route.query
  router.replace({ query: rest })
}

async function loadSpecies() {
  try {
    species.value = await api.get('/species')
  } catch {
    error.value = t('species.couldNotLoad')
  } finally {
    loading.value = false
  }
}

async function loadPlants() {
  try {
    const list = await api.get('/plants')
    plants.value = list
    plantsError.value = ''
    const map = {}
    for (const p of list) map[p.species.id] = (map[p.species.id] || 0) + (p.quantity || 0)
    counts.value = map
  } catch {
    plantsError.value = t('plants.couldNotLoad')
  }
}

// --- My plants section ---
// ponytail: moisture is sensor data — none in Phase 1, so cards show "—".
const HEALTH_RANK = { dead: 0, dying: 1, sick: 2, stressed: 3, unknown: 4, good: 5, excellent: 6 }

const sort = ref('condition') // condition | moisture | name | species
const SORTS = ['condition', 'moisture', 'name', 'species']
const sorted = computed(() => {
  const list = [...plants.value]
  const name = (p) => (p.name || p.species.common_name || '').toLowerCase()
  if (sort.value === 'name') return list.sort((a, b) => name(a).localeCompare(name(b)))
  if (sort.value === 'species') return list.sort((a, b) => (a.species.common_name || '').toLowerCase().localeCompare((b.species.common_name || '').toLowerCase()))
  if (sort.value === 'condition') return list.sort((a, b) => (HEALTH_RANK[a.health_status] ?? 9) - (HEALTH_RANK[b.health_status] ?? 9))
  return list // moisture: no sensor data, keep order
})

// --- add plant: two-step wizard (1 = choose species, 2 = details + container) ---
const showAdd = ref(false)
const addStep = ref(1)
const addTab = ref('library') // 'library' | 'trefle'
const addQ = ref('') // library filter
const addSel = ref(null) // chosen species summary
const addSource = ref('library') // where addSel came from (badge)
const addDetail = ref(null) // fetched SpeciesDetail (care_profile, family) for step 2
const addForm = ref(null)
const adding = ref(false)
const addError = ref('')

// 4 quick stages shown in the design → backend status values
const QUICK_STATUS = [['seeded', 'enum.status.seeded'], ['growing', 'enum.status.growing'], ['flowering', 'enum.status.flowering'], ['fruiting', 'enum.status.fruiting']]

const addLibrary = computed(() => {
  const s = addQ.value.trim().toLowerCase()
  if (!s) return species.value
  return species.value.filter((x) => `${x.common_name} ${x.latin_name || ''}`.toLowerCase().includes(s))
})

// Trefle tab
const addTrefleQ = ref('')
const addTrefleResults = ref([])
const addTrefleBusy = ref(false)
const addTrefleMsg = ref('')

async function openAdd() {
  addStep.value = 1
  addTab.value = 'library'
  addQ.value = ''
  addSel.value = null
  addDetail.value = null
  addError.value = ''
  addTrefleQ.value = ''
  addTrefleResults.value = []
  addTrefleMsg.value = ''
  showAdd.value = true
  if (!containers.value.length) {
    try { containers.value = await api.get('/containers') } catch { /* pot picker just stays empty */ }
  }
}

function pickSpecies(s, source = 'library') {
  addSel.value = s
  addSource.value = source
}

async function addTrefleSearch() {
  if (!addTrefleQ.value.trim()) return
  addTrefleMsg.value = ''
  addTrefleResults.value = []
  addTrefleBusy.value = true
  try {
    addTrefleResults.value = await api.get(`/species/search?q=${encodeURIComponent(addTrefleQ.value)}`)
    if (!addTrefleResults.value.length) addTrefleMsg.value = t('import.noMatches')
  } catch (e) {
    addTrefleMsg.value = trefleError(e)
  } finally {
    addTrefleBusy.value = false
  }
}

// Pick a Trefle result: reuse the local copy if already imported, else import then pick.
async function pickTrefle(r) {
  const existing = species.value.find((s) => s.trefle_id === r.trefle_id)
  if (existing) { pickSpecies(existing, 'library'); addTab.value = 'library'; return }
  addTrefleBusy.value = true
  try {
    const created = await api.post('/species/import', { trefle_id: r.trefle_id })
    await loadSpecies()
    pickSpecies(created, 'trefle')
    addTab.value = 'library'
  } catch (e) {
    addTrefleMsg.value = trefleError(e)
  } finally {
    addTrefleBusy.value = false
  }
}

async function goStep2() {
  if (!addSel.value) return
  addForm.value = {
    name: addSel.value.common_name || '',
    status: 'seeded',
    quantity: 1,
    planted_at: today(),
    notes: '',
    container_id: '',
  }
  addError.value = ''
  addStep.value = 2
  // fetch care profile + family for the summary/care row
  addDetail.value = null
  try { addDetail.value = await api.get(`/species/${addSel.value.id}`) } catch { /* care row just stays sparse */ }
}

// 4 care cells for the step-2 summary (— where Trefle has no value).
function addCareCells(cp) {
  cp = cp || {}
  const r = (a, b) => [a, b].filter((x) => x != null).join(' – ')
  return [
    [t('care.sun'), cp.sun_requirement ? tEnum('sun', cp.sun_requirement) : '—', 'sun'],
    [t('care.water'), cp.water_requirement ? tEnum('water', cp.water_requirement) : '—', 'drop'],
    [t('care.moisture'), cp.soil_moisture_preference ? tEnum('moisture', cp.soil_moisture_preference) : '—', 'drop'],
    [t('care.temperature'), cp.temperature_min_c != null || cp.temperature_max_c != null ? `${r(cp.temperature_min_c, cp.temperature_max_c)} °C` : '—', 'temp'],
  ]
}

function containerMeta(c) {
  return [materialName(c.material), c.volume_liters != null ? `${c.volume_liters} L` : null].filter(Boolean).join(' · ')
}

async function createPlant() {
  const f = addForm.value
  if (!addSel.value) return
  adding.value = true
  addError.value = ''
  try {
    await api.post('/plants', {
      plant_species_id: addSel.value.id,
      container_id: f.container_id || null,
      name: f.name.trim() || null,
      status: f.status,
      quantity: Math.max(1, Number(f.quantity) || 1),
      planted_at: f.planted_at || null,
      notes: f.notes.trim() || null,
      health_status: 'good',
    })
    await loadPlants()
    showAdd.value = false
  } catch (e) {
    addError.value = apiMessage(e, { 403: 'edit.errNoPermission' }, 'plants.createError')
  } finally {
    adding.value = false
  }
}

// --- plant detail popup ---
const showPlant = ref(false)
const plantDetail = ref(null)
const plantLoading = ref(false)

async function openPlant(id) {
  showPlant.value = true
  plantLoading.value = true
  plantDetail.value = null
  try { plantDetail.value = await api.get(`/plants/${id}`) } catch { showPlant.value = false } finally { plantLoading.value = false }
}

function gotoSpecies(id) {
  showPlant.value = false
  if (selectedId.value !== id) select(id)
  document.querySelector('.wt-content')?.scrollTo({ top: 0, behavior: 'smooth' })
}

function gotoContainer(id) {
  showPlant.value = false
  router.push({ name: 'pots', query: { open: id } })
}

// inline-edit notes (NotesBox) — patch just the notes field
async function savePlantNotes(v) {
  if (!plantDetail.value) return
  try {
    plantDetail.value = await api.patch(`/plants/${plantDetail.value.id}`, { notes: v || null })
    await loadPlants()
  } catch (e) {
    toast(apiMessage(e, { 403: 'edit.errNoPermission' }, 'plants.editError'))
  }
}
async function saveSpeciesNotes(v) {
  if (!detail.value) return
  try {
    detail.value = await api.patch(`/species/${detail.value.id}`, { notes: v || null })
    await loadSpecies()
  } catch (e) {
    toast(apiMessage(e, { 403: 'edit.errNoPermission' }, 'edit.errGeneric'))
  }
}

function potMeta(c) {
  const dims = [c.length_cm, c.width_cm, c.height_cm].filter((x) => x != null)
  return [
    c.container_type ? tEnum('containerType', c.container_type) : null,
    materialName(c.material),
    dims.length ? `${dims.join(' × ')} cm` : null,
    c.volume_liters != null ? `${c.volume_liters} L` : null,
  ].filter(Boolean).join(' · ')
}

// --- edit plant ---
const showPlantEdit = ref(false)
const plantEditForm = ref(null)
const plantSaving = ref(false)
const plantEditError = ref('')

async function openPlantEdit() {
  const d = plantDetail.value
  if (!d) return
  plantEditForm.value = {
    name: d.name || '',
    status: d.status,
    health_status: d.health_status,
    quantity: d.quantity,
    planted_at: d.planted_at || '',
    expected_harvest_start: d.expected_harvest_start || '',
    expected_harvest_end: d.expected_harvest_end || '',
    notes: d.notes || '',
    container_id: d.container?.id || '',
  }
  plantEditError.value = ''
  showPlantEdit.value = true
  if (!containers.value.length) {
    try { containers.value = await api.get('/containers') } catch { /* pot picker stays empty */ }
  }
}

async function savePlantEdit() {
  const f = plantEditForm.value
  plantSaving.value = true
  plantEditError.value = ''
  try {
    const updated = await api.patch(`/plants/${plantDetail.value.id}`, {
      name: f.name.trim() || null,
      status: f.status,
      health_status: f.health_status,
      quantity: Math.max(1, Number(f.quantity) || 1),
      planted_at: f.planted_at || null,
      expected_harvest_start: f.expected_harvest_start || null,
      expected_harvest_end: f.expected_harvest_end || null,
      notes: f.notes.trim() || null,
      container_id: f.container_id || null,
    })
    plantDetail.value = updated
    await loadPlants()
    showPlantEdit.value = false
  } catch (e) {
    plantEditError.value = apiMessage(e, { 403: 'edit.errNoPermission' }, 'plants.editError')
  } finally {
    plantSaving.value = false
  }
}

const showPlantDelete = ref(false)
async function deletePlant() {
  showPlantDelete.value = false
  plantSaving.value = true
  try {
    await api.del(`/plants/${plantDetail.value.id}`)
    showPlantEdit.value = false
    showPlant.value = false
    await loadPlants()
  } catch (e) {
    toast(apiMessage(e, { 403: 'edit.deleteNoPermission' }, 'plants.deleteError'))
  } finally {
    plantSaving.value = false
  }
}

async function select(id) {
  if (selectedId.value === id) {
    selectedId.value = null
    detail.value = null
    return
  }
  selectedId.value = id
  detail.value = null
  detailError.value = ''
  try {
    detail.value = await api.get(`/species/${id}`)
  } catch {
    detailError.value = t('species.couldNotLoadDetail')
  }
}

// --- edit species ---
const showEdit = ref(false)
const editForm = ref(null)
const editOriginal = ref('')
const allTags = ref([])
const newTag = ref('')
const saving = ref(false)
const editError = ref('')

const SUN_OPTS = ['', 'full_sun', 'partial_sun', 'partial_shade', 'shade', 'unknown']
const WATER_OPTS = ['', 'low', 'medium', 'high', 'unknown']
const MOIST_OPTS = ['', 'dry', 'slightly_dry', 'moderate', 'moist', 'wet', 'unknown']
const GROWTH_OPTS = ['', 'slow', 'medium', 'fast', 'unknown']
const CATEGORY_OPTS = ['', 'herb', 'vegetable', 'fruit', 'flower', 'houseplant', 'shrub', 'tree', 'succulent', 'other']
const STATUS_OPTS = ['planned', 'seeded', 'germinating', 'growing', 'flowering', 'fruiting', 'harvested', 'dormant', 'dead', 'removed']
const HEALTH_OPTS = ['unknown', 'excellent', 'good', 'stressed', 'sick', 'dying', 'dead']

const numOrNull = (v) => (v === '' || v === null || v === undefined || Number.isNaN(Number(v)) ? null : Number(v))
const intOrNull = (v) => {
  const n = numOrNull(v)
  return n == null ? null : Math.round(n)
}
const snapshot = (f) => JSON.stringify({ ...f, tagIds: [...f.tagIds].sort() })

const editDirty = computed(() => editForm.value && snapshot(editForm.value) !== editOriginal.value)
const canSave = computed(() => editDirty.value && editForm.value && editForm.value.common_name.trim())

async function openEdit() {
  const d = detail.value
  if (!d) return
  const cp = d.care_profile || {}
  editForm.value = {
    common_name: d.common_name || '',
    latin_name: d.latin_name || '',
    family: d.family || '',
    category: d.category || '',
    notes: d.notes || '',
    sun: cp.sun_requirement || '',
    water: cp.water_requirement || '',
    moisture: cp.soil_moisture_preference || '',
    growth: cp.growth_rate || '',
    tempMin: cp.temperature_min_c ?? '',
    tempMax: cp.temperature_max_c ?? '',
    phMin: cp.ph_min ?? '',
    phMax: cp.ph_max ?? '',
    height: cp.mature_height_cm ?? '',
    spacing: cp.spacing_cm ?? '',
    trefle_id: d.trefle_id ?? null,
    tagIds: new Set((d.tags || []).map((t) => t.id)),
  }
  editOriginal.value = snapshot(editForm.value)
  editError.value = ''
  showEdit.value = true
  if (!allTags.value.length) {
    try { allTags.value = await api.get('/species/tags') } catch { /* non-fatal */ }
  }
}

function toggleTag(id) {
  const s = editForm.value.tagIds
  s.has(id) ? s.delete(id) : s.add(id)
}

async function addTag() {
  const name = newTag.value.trim()
  if (!name) return
  const existing = allTags.value.find((t) => t.name.toLowerCase() === name.toLowerCase())
  if (existing) {
    editForm.value.tagIds.add(existing.id)
    newTag.value = ''
    return
  }
  try {
    const tag = await api.post('/species/tags', { name })
    allTags.value.push(tag)
    editForm.value.tagIds.add(tag.id)
    newTag.value = ''
  } catch (e) {
    editError.value = apiMessage(e, { 403: 'edit.tagNoPermission' }, 'edit.tagError')
  }
}

async function saveEdit() {
  if (!canSave.value) return
  const f = editForm.value
  saving.value = true
  editError.value = ''
  try {
    const updated = await api.patch(`/species/${detail.value.id}`, {
      common_name: f.common_name.trim(),
      latin_name: f.latin_name || null,
      family: f.family || null,
      category: f.category || null,
      notes: f.notes || null,
      tag_ids: [...f.tagIds],
      care_profile: {
        sun_requirement: f.sun || null,
        water_requirement: f.water || null,
        soil_moisture_preference: f.moisture || null,
        growth_rate: f.growth || null,
        temperature_min_c: numOrNull(f.tempMin),
        temperature_max_c: numOrNull(f.tempMax),
        ph_min: numOrNull(f.phMin),
        ph_max: numOrNull(f.phMax),
        mature_height_cm: intOrNull(f.height),
        spacing_cm: intOrNull(f.spacing),
      },
    })
    detail.value = updated
    await loadSpecies()
    showEdit.value = false
  } catch (e) {
    editError.value = apiMessage(e, { 403: 'edit.errNoPermission' }, 'edit.errGeneric')
  } finally {
    saving.value = false
  }
}

const showConfirm = ref(false)

function askDelete() {
  showConfirm.value = true
}

async function confirmDelete() {
  if (!detail.value) return
  showConfirm.value = false
  saving.value = true
  try {
    await api.del(`/species/${detail.value.id}`)
    showEdit.value = false
    selectedId.value = null
    detail.value = null
    await loadSpecies()
  } catch (e) {
    toast(e.status === 409 ? e.message : apiMessage(e, { 403: 'edit.deleteNoPermission' }, 'edit.deleteError'))
  } finally {
    saving.value = false
  }
}

const trefleError = (e) => apiMessage(e, { 503: 'import.err503', 403: 'import.err403', 409: 'import.err409' }, 'import.errGeneric')

async function searchTrefle() {
  if (!trefleQ.value.trim()) return
  trefleMsg.value = ''
  trefleResults.value = []
  selectedResult.value = null
  preview.value = null
  trefleBusy.value = true
  try {
    trefleResults.value = await api.get(`/species/search?q=${encodeURIComponent(trefleQ.value)}`)
    if (!trefleResults.value.length) trefleMsg.value = t('import.noMatches')
  } catch (e) {
    trefleMsg.value = trefleError(e)
  } finally {
    trefleBusy.value = false
  }
}

async function selectResult(r) {
  selectedResult.value = r
  preview.value = null
  previewLoading.value = true
  try {
    preview.value = await api.get(`/species/preview?trefle_id=${r.trefle_id}`)
  } catch (e) {
    trefleMsg.value = trefleError(e)
    selectedResult.value = null
  } finally {
    previewLoading.value = false
  }
}

async function doImport() {
  if (!selectedResult.value) return
  importing.value = true
  try {
    const created = await api.post('/species/import', { trefle_id: selectedResult.value.trefle_id })
    await loadSpecies()
    closeImport()
    await select(created.id)
  } catch (e) {
    trefleMsg.value = trefleError(e)
  } finally {
    importing.value = false
  }
}

function closeImport() {
  showImport.value = false
  trefleQ.value = ''
  trefleResults.value = []
  trefleMsg.value = ''
  selectedResult.value = null
  preview.value = null
}

// Fixed 8-cell care grid for the preview (— where Trefle has no value).
function previewCare(cp) {
  cp = cp || {}
  const r = (a, b) => [a, b].filter((x) => x != null).join(' – ')
  return [
    [t('care.sun'), cp.sun_requirement ? tEnum('sun', cp.sun_requirement) : '—', 'sun'],
    [t('care.water'), cp.water_requirement ? tEnum('water', cp.water_requirement) : '—', 'drop'],
    [t('care.moisture'), cp.soil_moisture_preference ? tEnum('moisture', cp.soil_moisture_preference) : '—', 'drop'],
    [t('care.temperature'), cp.temperature_min_c != null || cp.temperature_max_c != null ? `${r(cp.temperature_min_c, cp.temperature_max_c)} °C` : '—', 'temp'],
    [t('care.soilPh'), cp.ph_min != null || cp.ph_max != null ? r(cp.ph_min, cp.ph_max) : '—', 'ph'],
    [t('care.growthRate'), cp.growth_rate ? tEnum('growth', cp.growth_rate) : '—', 'growth'],
    [t('care.matureHeight'), cp.mature_height_cm != null ? `${cp.mature_height_cm} cm` : '—', 'height'],
    [t('care.spacing'), cp.spacing_cm != null ? `${cp.spacing_cm} cm` : '—', 'spacing'],
  ]
}

// single-path icons (sun packs its circle as a subpath)
const ICON = {
  sun: 'M12 3v2M12 19v2M5.2 5.2l1.4 1.4M17.4 17.4l1.4 1.4M3 12h2M19 12h2M5.2 18.8l1.4-1.4M17.4 6.6l1.4-1.4M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z',
  drop: 'M12 3s5.5 5.3 5.5 9.2A5.5 5.5 0 0 1 12 18a5.5 5.5 0 0 1-5.5-5.8C6.5 8.3 12 3 12 3z',
  temp: 'M14 14.8V5a2 2 0 1 0-4 0v9.8a4 4 0 1 0 4 0z',
  ph: 'M9 3h6M10 3v6L5.5 17A2 2 0 0 0 7.3 20h9.4a2 2 0 0 0 1.8-3L14 9V3',
  growth: 'M12 20V5M6 11l6-6 6 6',
  height: 'M12 3v18M8 7l4-4 4 4M8 17l4 4 4-4',
  spacing: 'M3 12h18M7 8l-4 4 4 4M17 8l4 4-4 4',
}

// [label, value, iconKey] for present care-profile fields, in display order.
function careRows(cp) {
  if (!cp) return []
  const range = (a, b) => [a, b].filter((x) => x != null).join(' – ')
  const rows = []
  if (cp.sun_requirement) rows.push([t('care.sun'), tEnum('sun', cp.sun_requirement), 'sun'])
  if (cp.water_requirement) rows.push([t('care.water'), tEnum('water', cp.water_requirement), 'drop'])
  if (cp.soil_moisture_preference) rows.push([t('care.moisture'), tEnum('moisture', cp.soil_moisture_preference), 'drop'])
  if (cp.temperature_min_c != null || cp.temperature_max_c != null) rows.push([t('care.temperature'), `${range(cp.temperature_min_c, cp.temperature_max_c)} °C`, 'temp'])
  if (cp.ph_min != null || cp.ph_max != null) rows.push([t('care.soilPh'), range(cp.ph_min, cp.ph_max), 'ph'])
  if (cp.growth_rate) rows.push([t('care.growthRate'), tEnum('growth', cp.growth_rate), 'growth'])
  if (cp.mature_height_cm != null) rows.push([t('care.matureHeight'), `${cp.mature_height_cm} cm`, 'height'])
  if (cp.spacing_cm != null) rows.push([t('care.spacing'), `${cp.spacing_cm} cm`, 'spacing'])
  return rows
}
</script>

<template>
  <!-- Top of the Plants page: the species library. Plant instance cards go below (TODO). -->
  <div class="wt-card wt-card-pad">
    <div class="wt-card-h">
      <div>
        <div class="wt-eyebrow">{{ t('species.library') }}</div>
        <div class="wt-card-title" style="margin-top: 4px">{{ t('species.species') }}<span class="sub">{{ species.length }}</span></div>
      </div>
      <div class="sp-spacer"></div>
      <div v-if="pageCount > 1" class="sp-pager">
        <button type="button" class="sp-pager-btn" :disabled="page === 0" :title="t('species.prev')" @click="page--">
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 6l-6 6 6 6" /></svg>
        </button>
        <span class="sp-pager-page">{{ page + 1 }} / {{ pageCount }}</span>
        <button type="button" class="sp-pager-btn" :disabled="page >= pageCount - 1" :title="t('species.next')" @click="page++">
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6l6 6-6 6" /></svg>
        </button>
      </div>
      <input v-model="q" class="wt-search" type="search" :placeholder="t('species.searchPlaceholder')" />
      <button type="button" class="wt-btn ghost" @click="showImport = !showImport">
        <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12M7 10l5 5 5-5M5 21h14" /></svg>
        {{ t('species.import') }}
      </button>
    </div>

    <div v-if="loading" class="sp-msg">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="sp-msg">{{ error }}</div>

    <template v-else>
      <div v-if="filtered.length" class="wt-spgrid">
        <div v-for="s in paged" :key="s.id" class="wt-spcell"
          :class="{ 'is-sel': selectedId === s.id }" @click="select(s.id)">
          <img v-if="s.image_url" :src="s.image_url" class="imp-photo" alt="" loading="lazy" />
          <span v-else class="wt-sprow-ico">
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
              <path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 3 6 3 9a7 7 0 0 1-7 7h-4z" />
              <path d="M2 22c2-5 6-7 9-9" />
            </svg>
          </span>
          <div style="min-width: 0">
            <div class="sp-name">{{ s.common_name }}</div>
            <div class="sp-latin">{{ s.latin_name || tEnum('category', s.category) || '—' }}</div>
          </div>
          <span v-if="counts[s.id]" class="sp-count">{{ counts[s.id] }}×</span>
        </div>
      </div>
      <div v-else class="sp-msg">{{ t('species.noMatch', { q }) }}</div>

      <!-- Selected species detail -->
      <div v-if="detailError" class="sp-msg">{{ detailError }}</div>
      <div v-else-if="detail" class="wt-spdetail">
        <div class="sp-d-head">
          <img v-if="detail.image_url" :src="detail.image_url" class="imp-photo-lg" alt="" />
          <span v-else class="sp-d-ico">
            <svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
              <path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 3 6 3 9a7 7 0 0 1-7 7h-4z" />
              <path d="M2 22c2-5 6-7 9-9" />
            </svg>
          </span>
          <div class="sp-d-title">
            <div class="sp-d-name-row">
              <span class="sp-d-name">{{ detail.common_name }}</span>
              <span v-if="detail.latin_name" class="sp-latin">{{ detail.latin_name }}<template v-if="detail.family"> · {{ detail.family }}</template></span>
            </div>
            <div class="sp-chips">
              <span v-if="detail.category" class="wt-chip cat">{{ tEnum('category', detail.category) }}</span>
              <span v-for="tag in detail.tags || []" :key="tag.id" class="wt-chip leaf">{{ pretty(tag.name) }}</span>
              <span v-if="detail.trefle_id" class="wt-chip">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12M7 10l5 5 5-5M5 21h14" /></svg>
                Trefle · #{{ detail.trefle_id }}
              </span>
            </div>
          </div>
          <div class="sp-d-actions">
            <span v-if="selectedCount" class="wt-chip leaf">{{ t('species.planted', { n: selectedCount }) }}</span>
            <button type="button" class="wt-btn ghost sp-edit" @click="openEdit">
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z" /></svg>
              {{ t('species.edit') }}
            </button>
          </div>
        </div>

        <div v-if="careRows(detail.care_profile).length" class="sp-care">
          <div v-for="[k, v, ico] in careRows(detail.care_profile)" :key="k" class="wt-care-mini">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="ICON[ico]" /></svg>
            <span class="k">{{ k }}</span><span class="v">{{ v }}</span>
          </div>
        </div>

        <NotesBox :text="detail.notes || ''" @save="saveSpeciesNotes" />
      </div>
    </template>
  </div>

  <!-- My plants: instance cards -->
  <div class="wt-card wt-card-pad mp-card">
    <div class="wt-card-h">
      <div class="mp-title-row">
        <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s-7-4.5-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 11c0 5.5-7 10-7 10z" style="display:none" /><path d="M21 10c0 6-9 11-9 11s-9-5-9-11a9 9 0 0 1 9-9 9 9 0 0 1 9 9z" /><circle cx="12" cy="10" r="2.4" /></svg>
        <span class="wt-card-title mp-title">{{ t('plants.title') }}<span class="sub">{{ plants.length }}</span></span>
      </div>
      <div class="sp-spacer"></div>
      <span v-if="plants.length" class="mp-caption">{{ t('plants.caption.' + sort) }}</span>
      <div v-if="plants.length" class="wt-sort">
        <button v-for="s in SORTS" :key="s" type="button" :class="{ 'is-on': sort === s }" @click="sort = s">{{ t('plants.sort.' + s) }}</button>
      </div>
      <button v-if="canWrite" type="button" class="wt-btn primary" @click="openAdd">
        <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14" /></svg>
        {{ t('plants.addPlant') }}
      </button>
    </div>

    <div v-if="plants.length" class="mp-grid">
      <div v-for="p in sorted" :key="p.id" class="wt-plantcard" @click="openPlant(p.id)">
        <img v-if="p.species.image_url" :src="p.species.image_url" class="mp-thumb-img" alt="" loading="lazy" />
        <span v-else class="wt-plant-thumb">
          <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="14" rx="2" /><circle cx="9" cy="11" r="2" /><path d="M21 17l-5-5-7 7" /></svg>
        </span>
        <div class="mp-body">
          <div class="mp-head">
            <span class="mp-name">{{ p.name || p.species.common_name }}</span>
            <span v-if="p.species.common_name && p.species.common_name !== (p.name || '')" class="mp-variety">{{ p.species.common_name }}</span>
            <span class="sp-spacer"></span>
            <HealthBadge :status="p.health_status" />
          </div>
          <div class="mp-chips">
            <span class="wt-chip leaf">{{ tEnum('status', p.status) }}</span>
            <span class="wt-chip">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8h12l-1 9a2 2 0 0 1-2 1.8H9A2 2 0 0 1 7 17L6 8zM5 8l1-3h12l1 3" /></svg>
              {{ p.container ? p.container.name : t('plants.noPot') }}
            </span>
            <span v-if="p.quantity > 1" class="wt-chip">{{ p.quantity }}×</span>
          </div>
          <div class="mp-moist">
            <div class="mp-mbar"></div>
            <span class="mp-mval">{{ t('common.none') }}</span>
          </div>
        </div>
      </div>
    </div>
    <div v-else class="sp-msg">{{ plantsError || t('plants.empty') }}</div>
  </div>

  <!-- Add-plant wizard (step 1: choose species · step 2: details + container) -->
  <div v-if="showAdd" class="wt-modal-overlay" @click.self="!adding && (showAdd = false)">
    <div class="add-modal">
      <div class="imp-head">
        <span class="imp-head-ico">
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 3 6 3 9a7 7 0 0 1-7 7h-4z" /><path d="M2 22c2-5 6-7 9-9" /></svg>
        </span>
        <div>
          <div class="imp-title">{{ t('plants.addPlant') }}</div>
          <div class="imp-sub">{{ addStep === 1 ? t('plants.chooseSpecies') : t('plants.plantDetails') }}<template v-if="addStep === 2 && addSel"> · <span class="add-crumb">{{ addSel.common_name }}</span></template></div>
        </div>
        <button type="button" class="wt-modal-x" :title="t('common.close')" @click="showAdd = false">×</button>
      </div>

      <div class="add-steps"><span class="is-on"></span><span :class="{ 'is-on': addStep === 2 }"></span></div>

      <!-- STEP 1 -->
      <div v-if="addStep === 1" class="add-body">
        <div class="add-tabs">
          <button type="button" class="add-tab" :class="{ 'is-on': addTab === 'library' }" @click="addTab = 'library'">{{ t('plants.myLibrary') }} · {{ species.length }}</button>
          <button type="button" class="add-tab" :class="{ 'is-on': addTab === 'trefle' }" @click="addTab = 'trefle'">{{ t('plants.searchTrefle') }}</button>
        </div>

        <template v-if="addTab === 'library'">
          <div class="imp-search add-search">
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7" /><path d="M21 21l-4-4" /></svg>
            <input v-model="addQ" type="search" :placeholder="t('plants.searchLibrary')" />
          </div>
          <div v-if="addLibrary.length" class="add-splist">
            <button v-for="s in addLibrary" :key="s.id" type="button" class="add-spcard" :class="{ 'is-sel': addSel && addSel.id === s.id }" @click="pickSpecies(s)">
              <img v-if="s.image_url" :src="s.image_url" class="imp-photo" alt="" loading="lazy" />
              <span v-else class="wt-sprow-ico">
                <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 3 6 3 9a7 7 0 0 1-7 7h-4z" /><path d="M2 22c2-5 6-7 9-9" /></svg>
              </span>
              <div class="add-spcard-main">
                <div class="sp-name">{{ s.common_name }}</div>
                <div class="sp-latin">{{ s.latin_name || '—' }}</div>
                <div v-if="s.category" class="add-spcard-tags"><span class="wt-chip">{{ tEnum('category', s.category) }}</span></div>
              </div>
              <svg v-if="addSel && addSel.id === s.id" class="add-check" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12l5 5 9-10" /></svg>
            </button>
          </div>
          <div v-else class="sp-msg">{{ t('species.noMatch', { q: addQ }) }}</div>
        </template>

        <template v-else>
          <div class="imp-row">
            <div class="imp-search">
              <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7" /><path d="M21 21l-4-4" /></svg>
              <input v-model="addTrefleQ" type="search" :placeholder="t('import.searchPlaceholder')" @keyup.enter="addTrefleSearch" />
            </div>
            <button type="button" class="wt-btn primary" :disabled="addTrefleBusy" @click="addTrefleSearch">{{ addTrefleBusy ? t('import.searching') : t('import.search') }}</button>
          </div>
          <div v-if="addTrefleResults.length" class="add-splist add-splist-1">
            <button v-for="r in addTrefleResults" :key="r.trefle_id" type="button" class="add-spcard" :disabled="addTrefleBusy" @click="pickTrefle(r)">
              <img v-if="r.image_url" :src="r.image_url" class="imp-photo" alt="" loading="lazy" />
              <span v-else class="wt-sprow-ico">
                <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 3 6 3 9a7 7 0 0 1-7 7h-4z" /><path d="M2 22c2-5 6-7 9-9" /></svg>
              </span>
              <div class="add-spcard-main">
                <div class="sp-name">{{ r.common_name || r.scientific_name || t('import.unknown') }}</div>
                <div class="sp-latin">{{ r.scientific_name }}<template v-if="r.family"> · {{ r.family }}</template></div>
              </div>
              <span v-if="isImported(r)" class="imp-inlib">{{ t('import.inLibrary') }}</span>
              <span v-else class="imp-id">#{{ r.trefle_id }}</span>
            </button>
          </div>
          <div v-else class="imp-empty">
            <svg class="imp-empty-ico" viewBox="0 0 24 24" width="40" height="40" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7" /><path d="M21 21l-4-4" /></svg>
            <div class="imp-empty-t">{{ t('import.emptyTitle') }}</div>
            <div class="imp-empty-s">{{ t('import.emptySub') }}</div>
            <div v-if="addTrefleMsg" class="imp-msg">{{ addTrefleMsg }}</div>
          </div>
        </template>
      </div>

      <!-- STEP 2 -->
      <div v-else class="add-body">
        <div class="add-summary">
          <span class="sp-d-ico">
            <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 3 6 3 9a7 7 0 0 1-7 7h-4z" /><path d="M2 22c2-5 6-7 9-9" /></svg>
          </span>
          <div class="add-summary-main">
            <div class="sp-d-name">{{ addSel.common_name }}</div>
            <div class="sp-latin">{{ addSel.latin_name }}<template v-if="addDetail && addDetail.family"> · {{ addDetail.family }}</template></div>
          </div>
          <span class="wt-chip leaf add-src">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 3 6 3 9a7 7 0 0 1-7 7h-4z" /><path d="M2 22c2-5 6-7 9-9" /></svg>
            {{ addSource === 'trefle' ? 'Trefle' : t('plants.myLibrary') }}
          </span>
        </div>

        <div class="add-care">
          <div v-for="[k, v, ico] in addCareCells(addDetail && addDetail.care_profile)" :key="k" class="wt-care-mini">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="ICON[ico]" /></svg>
            <span class="k">{{ k }}</span><span class="v">{{ v }}</span>
          </div>
        </div>

        <div class="edit-sec-head">{{ t('plants.plantDetailsLabel') }}</div>
        <div class="edit-grid">
          <div class="edit-field"><label>{{ t('plants.fName') }}</label><input v-model="addForm.name" class="edit-input" :placeholder="t('plants.fNamePlaceholder')" /></div>
          <div class="edit-field">
            <label>{{ t('plants.fStatus') }}</label>
            <div class="add-seg">
              <button v-for="[val, key] in QUICK_STATUS" :key="val" type="button" :class="{ 'is-on': addForm.status === val }" @click="addForm.status = val">{{ t(key) }}</button>
            </div>
          </div>
          <div class="edit-field"><label>{{ t('plants.fPlanted') }}</label><input v-model="addForm.planted_at" class="edit-input" type="date" /></div>
          <div class="edit-field">
            <label>{{ t('plants.fQuantity') }}</label>
            <div class="add-qty">
              <button type="button" @click="addForm.quantity = Math.max(1, addForm.quantity - 1)">−</button>
              <span>{{ addForm.quantity }}</span>
              <button type="button" @click="addForm.quantity++">+</button>
            </div>
          </div>
          <div class="edit-field" style="grid-column: 1 / -1"><label>{{ t('edit.notes') }} <span class="cf-opt">{{ t('plants.optional') }}</span></label>
            <textarea v-model="addForm.notes" class="edit-textarea" rows="2" :placeholder="t('plants.notesPlaceholder')"></textarea>
          </div>
        </div>

        <div class="edit-sec-head">{{ t('plants.container') }} <span class="cf-opt">{{ t('plants.containerOpt') }}</span></div>
        <div class="add-pots">
          <button type="button" class="add-pot" :class="{ 'is-sel': !addForm.container_id }" @click="addForm.container_id = ''">
            <div class="add-pot-n">{{ t('plants.noContainer') }}</div>
            <div class="add-pot-s">{{ t('plants.assignLater') }}</div>
          </button>
          <button v-for="c in containers" :key="c.id" type="button" class="add-pot" :class="{ 'is-sel': addForm.container_id === c.id }" @click="addForm.container_id = c.id">
            <div class="add-pot-n">
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8h12l-1 9a2 2 0 0 1-2 1.8H9A2 2 0 0 1 7 17L6 8zM5 8l1-3h12l1 3" /></svg>
              {{ c.name }}
            </div>
            <div class="add-pot-s">{{ containerMeta(c) || '—' }}</div>
          </button>
        </div>

        <div v-if="addError" class="imp-msg">{{ addError }}</div>
      </div>

      <!-- footer -->
      <div class="imp-foot">
        <button v-if="addStep === 2" type="button" class="wt-btn ghost" @click="addStep = 1">← {{ t('plants.back') }}</button>
        <button v-else type="button" class="wt-btn ghost" @click="showAdd = false">{{ t('common.cancel') }}</button>
        <div class="sp-spacer"></div>
        <template v-if="addStep === 1">
          <span v-if="addSel" class="add-selected">{{ t('plants.selected', { name: addSel.common_name }) }}</span>
          <button type="button" class="wt-btn primary" :disabled="!addSel" @click="goStep2">{{ t('plants.continue') }} →</button>
        </template>
        <button v-else type="button" class="wt-btn primary" :disabled="adding" @click="createPlant">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12l5 5 9-10" /></svg>
          {{ adding ? t('plants.adding') : t('plants.addPlant') }}
        </button>
      </div>
    </div>
  </div>

  <!-- Plant detail popup -->
  <div v-if="showPlant" class="wt-modal-overlay" @click.self="showPlant = false">
    <div class="pd-card">
      <div v-if="plantLoading" class="sp-msg">{{ t('common.loading') }}</div>
      <template v-else-if="plantDetail">
        <div class="pd-head">
          <img v-if="plantDetail.species.image_url" :src="plantDetail.species.image_url" class="pd-thumb-img" alt="" />
          <span v-else class="wt-plant-thumb">
            <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="14" rx="2" /><circle cx="9" cy="11" r="2" /><path d="M21 17l-5-5-7 7" /></svg>
          </span>
          <div class="pd-head-main">
            <div class="pd-name-row">
              <span class="pd-name">{{ plantDetail.name || plantDetail.species.common_name }}</span>
              <button type="button" class="pd-splink" @click="gotoSpecies(plantDetail.species.id)">
                {{ plantDetail.species.common_name }}
                <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17L17 7M9 7h8v8" /></svg>
              </button>
            </div>
            <div class="pd-chips">
              <span class="wt-chip leaf">{{ tEnum('status', plantDetail.status) }}</span>
              <HealthBadge :status="plantDetail.health_status" />
            </div>
          </div>
          <button type="button" class="wt-modal-x" :title="t('common.close')" @click="showPlant = false">×</button>
        </div>

        <div v-if="plantDetail.container" class="pd-pot">
          <span class="pd-pot-ico">
            <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8h12l-1 9a2 2 0 0 1-2 1.8H9A2 2 0 0 1 7 17L6 8zM5 8l1-3h12l1 3" /></svg>
          </span>
          <div class="pd-pot-main">
            <div class="pd-pot-n">{{ plantDetail.container.name }}</div>
            <div v-if="potMeta(plantDetail.container)" class="pd-pot-s">{{ potMeta(plantDetail.container) }}</div>
            <div v-if="plantDetail.container.soil_mix" class="pd-pot-s">{{ plantDetail.container.soil_mix.name }}</div>
          </div>
          <!-- ponytail: Zone link stays MOCK — watering_zone_id isn't exposed yet (see docs/frontend-todo.md). -->
          <div class="pd-pot-links">
            <button type="button" class="pd-pot-link" @click="gotoContainer(plantDetail.container.id)">{{ t('plants.openContainers') }} →</button>
            <span class="pd-pot-link is-mock" :title="t('plants.comingSoon')">
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2 3 7l9 5 9-5-9-5zM3 12l9 5 9-5M3 17l9 5 9-5" /></svg>
              {{ t('plants.zone') }} →
            </span>
          </div>
        </div>

        <!-- ponytail: MOCK panel — live sensor readings need hardware (Phase 2). Not connected. See docs/frontend-todo.md. -->
        <div class="pd-cond-head">
          <span class="pd-cond-eyebrow">{{ t('plants.potConditions') }}</span>
          <span class="pd-demo">{{ t('plants.demo') }}</span>
        </div>
        <div class="pd-conds">
          <div class="pd-cond">
            <span class="k"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="ICON.drop" /></svg>{{ t('plants.soilMoisture') }}</span>
            <span class="v">31%</span>
          </div>
          <div class="pd-cond">
            <span class="k"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="ICON.temp" /></svg>{{ t('plants.soilTemp') }}</span>
            <span class="v">23.6 °C</span>
          </div>
          <div class="pd-cond">
            <span class="k"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="ICON.sun" /></svg>{{ t('plants.light') }}</span>
            <span class="v">16.2 klx</span>
          </div>
          <div class="pd-cond">
            <span class="k"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="ICON.drop" /></svg>{{ t('plants.lastWatered') }}</span>
            <span class="v">{{ t('plants.demoTime') }}</span>
          </div>
        </div>
        <div class="pd-target">
          <div class="pd-tbar"><span class="pd-tband"></span><i style="width: 31%"></i></div>
          <span class="t">{{ t('plants.target') }} 30 – 50%</span>
        </div>
        <div class="pd-mocknote">{{ t('plants.mockNote') }}</div>

        <div class="pd-facts">
          <div class="pd-fact"><span class="l">{{ t('plants.planted') }}</span><span class="v">{{ fmtDay(plantDetail.planted_at) }}</span></div>
          <div class="pd-fact"><span class="l">{{ t('plants.fQuantity') }}</span><span class="v">× {{ plantDetail.quantity }}</span></div>
          <div class="pd-fact"><span class="l">{{ t('plants.harvest') }}</span><span class="v">{{ fmtHarvest(plantDetail.expected_harvest_start, plantDetail.expected_harvest_end) }}</span></div>
        </div>

        <NotesBox :text="plantDetail.notes || ''" :editable="canWrite" @save="savePlantNotes" />

        <div v-if="canWrite" class="pd-foot">
          <button type="button" class="wt-btn ghost" @click="openPlantEdit">
            <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z" /></svg>
            {{ t('plants.editPlant') }}
          </button>
        </div>
      </template>
    </div>
  </div>

  <!-- Edit-plant modal -->
  <div v-if="showPlantEdit && plantEditForm" class="wt-modal-overlay" @click.self="!plantSaving && (showPlantEdit = false)">
    <div class="add-modal">
      <div class="imp-head">
        <span class="imp-head-ico">
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z" /></svg>
        </span>
        <div>
          <div class="imp-title">{{ t('plants.editPlant') }}</div>
          <div class="imp-sub">{{ plantDetail && plantDetail.species.common_name }}</div>
        </div>
        <button type="button" class="wt-modal-x" :title="t('common.close')" @click="showPlantEdit = false">×</button>
      </div>

      <div class="edit-body">
        <div class="edit-grid">
          <div class="edit-field"><label>{{ t('plants.fName') }}</label><input v-model="plantEditForm.name" class="edit-input" :placeholder="t('plants.fNamePlaceholder')" /></div>
          <div class="edit-field"><label>{{ t('plants.fStatus') }}</label>
            <select v-model="plantEditForm.status" class="edit-input edit-select"><option v-for="v in STATUS_OPTS" :key="v" :value="v">{{ tEnum('status', v) }}</option></select>
          </div>
          <div class="edit-field"><label>{{ t('plants.fHealth') }}</label>
            <select v-model="plantEditForm.health_status" class="edit-input edit-select"><option v-for="v in HEALTH_OPTS" :key="v" :value="v">{{ tEnum('health', v) }}</option></select>
          </div>
          <div class="edit-field">
            <label>{{ t('plants.fQuantity') }}</label>
            <div class="add-qty">
              <button type="button" @click="plantEditForm.quantity = Math.max(1, plantEditForm.quantity - 1)">−</button>
              <span>{{ plantEditForm.quantity }}</span>
              <button type="button" @click="plantEditForm.quantity++">+</button>
            </div>
          </div>
          <div class="edit-field"><label>{{ t('plants.planted') }}</label><input v-model="plantEditForm.planted_at" class="edit-input" type="date" /></div>
          <div class="edit-field"><label>{{ t('plants.container') }}</label>
            <select v-model="plantEditForm.container_id" class="edit-input edit-select">
              <option value="">{{ t('plants.noContainer') }}</option>
              <option v-for="c in containers" :key="c.id" :value="c.id">{{ c.name }}</option>
            </select>
          </div>
          <div class="edit-field"><label>{{ t('plants.harvestStart') }}</label><input v-model="plantEditForm.expected_harvest_start" class="edit-input" type="date" /></div>
          <div class="edit-field"><label>{{ t('plants.harvestEnd') }}</label><input v-model="plantEditForm.expected_harvest_end" class="edit-input" type="date" /></div>
          <div class="edit-field" style="grid-column: 1 / -1"><label>{{ t('edit.notes') }}</label>
            <textarea v-model="plantEditForm.notes" class="edit-textarea" rows="2" :placeholder="t('plants.notesPlaceholder')"></textarea>
          </div>
        </div>
        <div v-if="plantEditError" class="imp-msg">{{ plantEditError }}</div>
      </div>

      <div class="imp-foot">
        <button type="button" class="wt-btn danger" :disabled="plantSaving" @click="showPlantDelete = true">{{ t('common.delete') }}</button>
        <div class="sp-spacer"></div>
        <button type="button" class="wt-btn ghost" @click="showPlantEdit = false">{{ t('common.cancel') }}</button>
        <button type="button" class="wt-btn primary" :disabled="plantSaving" @click="savePlantEdit">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12l5 5 9-10" /></svg>
          {{ plantSaving ? t('edit.saving') : t('edit.save') }}
        </button>
      </div>
    </div>
  </div>

  <!-- Import-from-Trefle modal (two-pane: search results | preview) -->
  <div v-if="showImport" class="wt-modal-overlay" @click.self="closeImport">
    <div class="imp-modal">
      <div class="imp-head">
        <span class="imp-head-ico">
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12M7 10l5 5 5-5M5 21h14" /></svg>
        </span>
        <div>
          <div class="imp-title">{{ t('import.title') }}</div>
          <div class="imp-sub">{{ t('import.subtitle') }}</div>
        </div>
        <button type="button" class="wt-modal-x" :title="t('common.close')" @click="closeImport">×</button>
      </div>

      <div class="imp-body">
        <!-- Left: search + results -->
        <div class="imp-left">
          <div class="imp-row">
            <div class="imp-search">
              <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7" /><path d="M21 21l-4-4" /></svg>
              <input v-model="trefleQ" type="search" :placeholder="t('import.searchPlaceholder')" @keyup.enter="searchTrefle" />
            </div>
            <button type="button" class="wt-btn primary" :disabled="trefleBusy" @click="searchTrefle">
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7" /><path d="M21 21l-4-4" /></svg>
              {{ trefleBusy ? t('import.searching') : t('import.search') }}
            </button>
          </div>

          <div v-if="trefleResults.length" class="imp-results">
            <button v-for="r in trefleResults" :key="r.trefle_id" type="button" class="imp-result"
              :class="{ 'is-sel': selectedResult && selectedResult.trefle_id === r.trefle_id }" @click="selectResult(r)">
              <img v-if="r.image_url" :src="r.image_url" class="imp-photo" alt="" loading="lazy" />
              <span v-else class="wt-sprow-ico">
                <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 3 6 3 9a7 7 0 0 1-7 7h-4z" /><path d="M2 22c2-5 6-7 9-9" /></svg>
              </span>
              <div>
                <div class="sp-name">{{ r.common_name || r.scientific_name || t('import.unknown') }}</div>
                <div class="sp-latin">{{ r.scientific_name }}<template v-if="r.family"> · {{ r.family }}</template></div>
              </div>
              <span v-if="isImported(r)" class="imp-inlib">{{ t('import.inLibrary') }}</span>
              <span v-else class="imp-id">#{{ r.trefle_id }}</span>
              <svg class="imp-chev" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6l6 6-6 6" /></svg>
            </button>
            <div class="imp-note">{{ t('import.results', trefleResults.length) }} · /plants/search?q={{ trefleQ }}</div>
          </div>

          <div v-else class="imp-empty">
            <svg class="imp-empty-ico" viewBox="0 0 24 24" width="40" height="40" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7" /><path d="M21 21l-4-4" /></svg>
            <div class="imp-empty-t">{{ t('import.emptyTitle') }}</div>
            <div class="imp-empty-s">{{ t('import.emptySub') }}</div>
            <div v-if="trefleMsg" class="imp-msg">{{ trefleMsg }}</div>
          </div>
        </div>

        <!-- Right: preview -->
        <div class="imp-right">
          <div v-if="previewLoading" class="imp-empty"><div class="imp-empty-t">{{ t('common.loading') }}</div></div>
          <div v-else-if="!preview" class="imp-empty">
            <svg class="imp-empty-ico" viewBox="0 0 24 24" width="44" height="44" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 3 6 3 9a7 7 0 0 1-7 7h-4z" /><path d="M2 22c2-5 6-7 9-9" /></svg>
            <div class="imp-empty-t">{{ t('import.selectTitle') }}</div>
            <div class="imp-empty-s">{{ t('import.selectSub') }}</div>
          </div>
          <div v-else class="imp-preview">
            <div class="sp-d-head">
              <img v-if="selectedResult.image_url" :src="selectedResult.image_url" class="imp-photo-lg" alt="" />
              <span v-else class="sp-d-ico">
                <svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 3 6 3 9a7 7 0 0 1-7 7h-4z" /><path d="M2 22c2-5 6-7 9-9" /></svg>
              </span>
              <div class="sp-d-title">
                <div class="sp-d-name-row">
                  <span class="sp-d-name">{{ preview.common_name }}</span>
                  <span v-if="preview.latin_name" class="sp-latin">{{ preview.latin_name }}<template v-if="preview.family"> · {{ preview.family }}</template></span>
                </div>
                <div class="sp-chips">
                  <span v-if="preview.category" class="wt-chip cat">{{ tEnum('category', preview.category) }}</span>
                  <span class="wt-chip">Trefle #{{ selectedResult.trefle_id }}</span>
                </div>
              </div>
            </div>

            <div class="imp-care-label"><span class="wt-eyebrow">{{ t('import.careProfile') }}</span><span class="wt-chip">{{ t('import.fromTrefle') }}</span></div>
            <div class="imp-care">
              <div v-for="[k, v, ico] in previewCare(preview.care_profile)" :key="k" class="wt-care-mini">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="ICON[ico]" /></svg>
                <span class="k">{{ k }}</span><span class="v">{{ v }}</span>
              </div>
            </div>

            <NotesBox :editable="false" :placeholder="t('import.notesHint')" />
          </div>
        </div>
      </div>

      <div class="imp-foot">
        <div class="imp-foot-status">
          {{ !selectedResult ? t('import.statusSelect')
            : isImported(selectedResult) ? t('import.statusAlready')
            : t('import.statusReady', { name: selectedResult.common_name || selectedResult.scientific_name }) }}
        </div>
        <div class="sp-spacer"></div>
        <button type="button" class="wt-btn ghost" @click="closeImport">{{ t('common.cancel') }}</button>
        <button type="button" class="wt-btn primary"
          :disabled="!selectedResult || importing || isImported(selectedResult)" @click="doImport">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12M7 10l5 5 5-5M5 21h14" /></svg>
          {{ importing ? t('import.importing') : t('import.title') }}
        </button>
      </div>
    </div>
  </div>

  <!-- Edit-species modal -->
  <div v-if="showEdit && editForm" class="wt-modal-overlay" @click.self="!saving && (showEdit = false)">
    <div class="edit-modal">
      <div class="imp-head">
        <span class="imp-head-ico">
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 3 6 3 9a7 7 0 0 1-7 7h-4z" /><path d="M2 22c2-5 6-7 9-9" /></svg>
        </span>
        <div>
          <div class="imp-title">{{ t('edit.title') }}</div>
          <div class="imp-sub" style="font-style: italic">{{ editForm.latin_name || editForm.common_name }}</div>
        </div>
        <div class="sp-spacer"></div>
        <span v-if="editForm.trefle_id" class="wt-chip">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12M7 10l5 5 5-5M5 21h14" /></svg>
          Trefle · #{{ editForm.trefle_id }}
        </span>
        <button type="button" class="wt-modal-x" :title="t('common.close')" @click="showEdit = false">×</button>
      </div>

      <div class="edit-body">
        <div class="edit-sec-head">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 3 6 3 9a7 7 0 0 1-7 7h-4z" /><path d="M2 22c2-5 6-7 9-9" /></svg>
          {{ t('edit.identity') }}
        </div>
        <div class="edit-grid">
          <div class="edit-field"><label>{{ t('edit.commonName') }}</label><input v-model="editForm.common_name" class="edit-input" /></div>
          <div class="edit-field"><label>{{ t('edit.scientificName') }}</label><input v-model="editForm.latin_name" class="edit-input" style="font-style: italic" /></div>
          <div class="edit-field"><label>{{ t('edit.family') }}</label><input v-model="editForm.family" class="edit-input" /></div>
          <div class="edit-field"><label>{{ t('edit.category') }}</label>
            <select v-model="editForm.category" class="edit-input edit-select"><option v-for="v in CATEGORY_OPTS" :key="v" :value="v">{{ v ? tEnum('category', v) : t('common.none') }}</option></select>
          </div>
        </div>

        <div class="edit-sec-head">{{ t('edit.tags') }}</div>
        <div class="edit-tags">
          <button v-for="tag in allTags" :key="tag.id" type="button" class="tag-toggle" :class="{ 'is-on': editForm.tagIds.has(tag.id) }" @click="toggleTag(tag.id)">
            <svg v-if="editForm.tagIds.has(tag.id)" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12l5 5 9-10" /></svg>
            {{ pretty(tag.name) }}
          </button>
          <input v-model="newTag" class="edit-addtag" :placeholder="t('edit.addTag')" @keyup.enter="addTag" />
        </div>

        <div class="edit-sec-head">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path :d="ICON.drop" /></svg>
          {{ t('edit.careProfile') }}
        </div>
        <div class="edit-grid">
          <div class="edit-care-field"><div class="lab"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="ICON.sun" /></svg>{{ t('care.sun') }}</div>
            <select v-model="editForm.sun" class="edit-input edit-select"><option v-for="v in SUN_OPTS" :key="v" :value="v">{{ v ? tEnum('sun', v) : t('common.none') }}</option></select></div>
          <div class="edit-care-field"><div class="lab"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="ICON.drop" /></svg>{{ t('care.water') }}</div>
            <select v-model="editForm.water" class="edit-input edit-select"><option v-for="v in WATER_OPTS" :key="v" :value="v">{{ v ? tEnum('water', v) : t('common.none') }}</option></select></div>
          <div class="edit-care-field"><div class="lab"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="ICON.drop" /></svg>{{ t('care.moisture') }}</div>
            <select v-model="editForm.moisture" class="edit-input edit-select"><option v-for="v in MOIST_OPTS" :key="v" :value="v">{{ v ? tEnum('moisture', v) : t('common.none') }}</option></select></div>
          <div class="edit-care-field"><div class="lab"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="ICON.temp" /></svg>{{ t('care.temperature') }}</div>
            <div class="edit-range">
              <input v-model.number="editForm.tempMin" class="edit-input edit-num" type="number" placeholder="min" />
              <span class="edit-dash">–</span>
              <input v-model.number="editForm.tempMax" class="edit-input edit-num" type="number" placeholder="max" />
              <span class="edit-unit">°C</span>
            </div></div>
          <div class="edit-care-field"><div class="lab"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="ICON.ph" /></svg>{{ t('care.soilPh') }}</div>
            <div class="edit-range">
              <input v-model.number="editForm.phMin" class="edit-input edit-num" type="number" step="0.1" placeholder="min" />
              <span class="edit-dash">–</span>
              <input v-model.number="editForm.phMax" class="edit-input edit-num" type="number" step="0.1" placeholder="max" />
            </div></div>
          <div class="edit-care-field"><div class="lab"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="ICON.growth" /></svg>{{ t('care.growthRate') }}</div>
            <select v-model="editForm.growth" class="edit-input edit-select"><option v-for="v in GROWTH_OPTS" :key="v" :value="v">{{ v ? tEnum('growth', v) : t('common.none') }}</option></select></div>
          <div class="edit-care-field"><div class="lab"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="ICON.height" /></svg>{{ t('care.matureHeight') }}</div>
            <div class="edit-range">
              <input v-model.number="editForm.height" class="edit-input edit-num" type="number" placeholder="0" />
              <span class="edit-unit">cm</span>
            </div></div>
          <div class="edit-care-field"><div class="lab"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="ICON.spacing" /></svg>{{ t('care.spacing') }}</div>
            <div class="edit-range">
              <input v-model.number="editForm.spacing" class="edit-input edit-num" type="number" placeholder="0" />
              <span class="edit-unit">cm</span>
            </div></div>
        </div>

        <div class="edit-sec-head">{{ t('edit.notes') }}</div>
        <textarea v-model="editForm.notes" class="edit-textarea" rows="3" :placeholder="t('edit.notesPlaceholder')"></textarea>

        <div v-if="editError" class="imp-msg">{{ editError }}</div>
      </div>

      <div class="imp-foot">
        <button type="button" class="wt-btn danger" :disabled="saving" @click="askDelete">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6M10 11v6M14 11v6" /></svg>
          {{ t('common.delete') }}
        </button>
        <div class="imp-foot-status" style="margin-left: 12px">{{ editDirty ? t('edit.unsaved') : t('edit.noChanges') }}</div>
        <div class="sp-spacer"></div>
        <button type="button" class="wt-btn ghost" @click="showEdit = false">{{ t('common.cancel') }}</button>
        <button type="button" class="wt-btn primary" :disabled="!canSave || saving" @click="saveEdit">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12l5 5 9-10" /></svg>
          {{ saving ? t('edit.saving') : t('edit.save') }}
        </button>
      </div>
    </div>
  </div>

  <!-- Delete plant confirmation -->
  <ConfirmDialog v-if="showPlantDelete"
    :title="t('plants.deleteTitle')"
    :text="t('plants.deleteText', { name: plantDetail?.name || plantDetail?.species.common_name })"
    :confirm-label="t('common.delete')"
    @confirm="deletePlant" @cancel="showPlantDelete = false" />

  <!-- Delete confirmation -->
  <ConfirmDialog v-if="showConfirm"
    :title="t('edit.deleteTitle')"
    :text="t('edit.deleteText', { name: detail?.common_name })"
    :confirm-label="t('common.delete')" :busy="saving"
    @confirm="confirmDelete" @cancel="showConfirm = false" />
</template>

<style scoped src="./PlantsView.css"></style>
