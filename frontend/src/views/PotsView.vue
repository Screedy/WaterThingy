<script setup>
import { ref, computed, watch, onMounted, nextTick } from 'vue'
import { storeToRefs } from 'pinia'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { api } from '@/lib/api'
import { toast } from '@/lib/toast'
import { tEnum, fmtDay, fmtHarvest, today } from '@/lib/format'
import { apiMessage } from '@/lib/errors'
import ConfirmDialog from '@/components/ConfirmDialog.vue'
import HealthBadge from '@/components/HealthBadge.vue'
import NotesBox from '@/components/NotesBox.vue'
import SoilMixModal from '@/components/SoilMixModal.vue'
import SelectInput from '@/components/SelectInput.vue'
import { useGardenStore } from '@/stores/garden'
import { useEscToClose } from '@/lib/useEscToClose'

const { t } = useI18n()
const { canWrite } = storeToRefs(useGardenStore())
const route = useRoute()
const router = useRouter()

// Close the topmost open popup first, mirroring each one's own click-outside guard
// (don't close mid-save). showSoil/showRemove are their own components (SoilMixModal,
// ConfirmDialog) that handle their own Escape — skip while either is open.
useEscToClose(() => {
  if (showSoil.value || showRemove.value || showDelete.value) return
  if (showAP.value) { if (!apSaving.value) showAP.value = false; return }
  if (showForm.value) { if (!saving.value) showForm.value = false; return }
})

const containers = ref([])
const plants = ref([])
const soils = ref([])
const loading = ref(true)
const error = ref('')
const openId = ref(null)

onMounted(async () => {
  await load()
  openFromQuery()
})
// Deep-link from the top-bar search: /pots?open=<container-id>. Also runs on same-page
// re-search (component doesn't remount just because the query changed).
watch(() => route.query.open, (id) => { if (id) openFromQuery() })

function openFromQuery() {
  const id = route.query.open
  if (!id || !containers.value.some((c) => c.id === id)) return
  tab.value = 'all'
  q.value = ''
  openId.value = id
  const { open, ...rest } = route.query
  router.replace({ query: rest })
  nextTick(() => document.getElementById('container-' + id)?.scrollIntoView({ behavior: 'smooth', block: 'center' }))
}

async function load() {
  loading.value = true
  try {
    const [c, p] = await Promise.all([api.get('/containers'), api.get('/plants')])
    containers.value = c
    plants.value = p
  } catch {
    error.value = t('pots.couldNotLoad')
  } finally {
    loading.value = false
  }
}

const plantsIn = (id) => plants.value.filter((p) => p.container && p.container.id === id)

// filter tabs + text search
const tab = ref('all')
const q = ref('')
const isPot = (c) => c.container_type === 'pot' || c.container_type === 'indoor_pot'
const isBox = (c) => c.container_type === 'balcony_box'
const counts = computed(() => ({
  all: containers.value.length,
  pots: containers.value.filter(isPot).length,
  boxes: containers.value.filter(isBox).length,
  empty: containers.value.filter((c) => !plantsIn(c.id).length).length,
}))
function matchQ(c) {
  const s = q.value.trim().toLowerCase()
  if (!s) return true
  const plantNames = plantsIn(c.id).map((p) => `${p.name || ''} ${p.species.common_name}`).join(' ')
  return `${c.name} ${c.material || ''} ${c.container_type || ''} ${plantNames}`.toLowerCase().includes(s)
}
const shown = computed(() => {
  let list = containers.value
  if (tab.value === 'pots') list = list.filter(isPot)
  else if (tab.value === 'boxes') list = list.filter(isBox)
  else if (tab.value === 'empty') list = list.filter((c) => !plantsIn(c.id).length)
  return list.filter(matchQ)
})

const stats = computed(() => ({
  capacity: containers.value.reduce((s, c) => s + (c.volume_liters || 0), 0),
  housed: plants.value.filter((p) => p.container).reduce((s, p) => s + (p.quantity || 0), 0),
  empty: counts.value.empty,
}))

function dims(c) {
  const d = [c.length_cm, c.width_cm, c.height_cm].filter((x) => x != null)
  return d.length ? `${d.join(' × ')} cm` : ''
}
function sizeVol(c) {
  return [dims(c), c.volume_liters != null ? `${c.volume_liters} L` : null].filter(Boolean).join(' · ')
}

function toggle(id) {
  openId.value = openId.value === id ? null : id
}

// --- create / edit container ---
// Type cards → [enum value, default shape]. Shape drives the volume formula.
const TYPE_CARDS = [
  ['pot', 'round'], ['balcony_box', 'rect'], ['raised_bed', 'rect'], ['indoor_pot', 'round'],
  ['greenhouse_bed', 'rect'], ['outdoor_bed', 'rect'], ['hydroponic_container', 'round'], ['other', 'rect'],
]
const ROUND_TYPES = new Set(['pot', 'indoor_pot', 'hydroponic_container'])
const MATERIALS = ['Terracotta', 'Glazed ceramic', 'Ceramic', 'Plastic', 'Recycled plastic', 'Fabric', 'Wood']
// Stored as free text (older rows vary in case and separator), so look the name up loosely.
const materialName = (m) => (m ? tEnum('material', m.toLowerCase().replace(/ /g, '_')) : '')

const showForm = ref(false)
const form = ref(null)
const editingId = ref(null)
const saving = ref(false)
const formError = ref('')
const formSnap = ref('')

// width = width_cm, depth = length_cm, height = height_cm (depth maps to the DB length column).
function blankForm() {
  return { name: '', container_type: 'pot', shape: 'round', material: '', volume_liters: '', width_cm: '', length_cm: '', height_cm: '', has_drainage: true, soil_mix_id: '', notes: '', volumeManual: false }
}
const snap = (f) => JSON.stringify({ ...f, volumeManual: undefined })

async function openCreate() {
  form.value = blankForm()
  editingId.value = null
  formError.value = ''
  formSnap.value = ''
  showForm.value = true
  if (!soils.value.length) { try { soils.value = await api.get('/soil-mixes') } catch { /* dropdown stays empty */ } }
}

async function openEdit(c) {
  form.value = {
    name: c.name || '', container_type: c.container_type || 'pot',
    shape: ROUND_TYPES.has(c.container_type) ? 'round' : 'rect',
    material: c.material || '',
    volume_liters: c.volume_liters ?? '', width_cm: c.width_cm ?? '', length_cm: c.length_cm ?? '', height_cm: c.height_cm ?? '',
    has_drainage: c.has_drainage ?? true, soil_mix_id: c.soil_mix?.id || '', notes: c.notes || '',
    volumeManual: c.volume_liters != null, // keep the stored value until a dimension changes
  }
  editingId.value = c.id
  formError.value = ''
  formSnap.value = snap(form.value)
  showForm.value = true
  if (!soils.value.length) { try { soils.value = await api.get('/soil-mixes') } catch { /* dropdown stays empty */ } }
}

function pickType(value, shape) {
  form.value.container_type = value
  form.value.shape = shape
  form.value.volumeManual = false
}
function pickMaterial(m) {
  form.value.material = form.value.material.toLowerCase() === m.toLowerCase() ? '' : m
}
const materialOn = (m) => form.value && form.value.material.toLowerCase() === m.toLowerCase()

// auto volume in litres from width × depth × height + shape (π·(w/2)·(d/2)·h for round/oval).
const autoVolume = computed(() => {
  const f = form.value
  if (!f) return null
  const w = Number(f.width_cm), h = Number(f.height_cm)
  const d = Number(f.length_cm) || w // square/circular if depth omitted
  if (!w || !h) return null
  const cm3 = f.shape === 'round' ? Math.PI * (w / 2) * (d / 2) * h : w * d * h
  return Math.round(cm3 / 100) / 10
})
// Dimensions / shape drive volume unless the user typed their own.
watch([() => form.value?.width_cm, () => form.value?.length_cm, () => form.value?.height_cm, () => form.value?.shape], () => {
  if (form.value && !form.value.volumeManual && autoVolume.value != null) form.value.volume_liters = autoVolume.value
})

const formDirty = computed(() => {
  if (!form.value) return false
  return editingId.value ? snap(form.value) !== formSnap.value : !!form.value.name.trim()
})

const num = (v) => (v === '' || v == null ? null : Number(v))

// --- soil mix management (from the container form's soil field) ---
const showSoil = ref(false)
const soilTarget = ref(null) // soil-mix object to edit, or null for new

function newSoil() { soilTarget.value = null; showSoil.value = true }
function editSoil() {
  soilTarget.value = soils.value.find((s) => s.id === form.value.soil_mix_id) || null
  showSoil.value = true
}
async function onSoilSaved(mix) {
  showSoil.value = false
  try { soils.value = await api.get('/soil-mixes') } catch { /* keep stale list */ }
  form.value.soil_mix_id = mix.id
}
function onSoilDeleted(id) {
  showSoil.value = false
  soils.value = soils.value.filter((s) => s.id !== id)
  if (form.value.soil_mix_id === id) form.value.soil_mix_id = ''
}

async function saveForm() {
  const f = form.value
  if (!f.name.trim()) return
  saving.value = true
  formError.value = ''
  const body = {
    name: f.name.trim(),
    container_type: f.container_type || null,
    material: f.material.trim() || null,
    volume_liters: num(f.volume_liters),
    length_cm: num(f.length_cm),
    width_cm: num(f.width_cm),
    height_cm: num(f.height_cm),
    has_drainage: f.has_drainage,
    soil_mix_id: f.soil_mix_id || null,
    notes: f.notes.trim() || null,
  }
  try {
    if (editingId.value) await api.patch(`/containers/${editingId.value}`, body)
    else await api.post('/containers', body)
    await load()
    showForm.value = false
  } catch (e) {
    formError.value = apiMessage(e, { 403: 'pots.noPermission' }, 'pots.saveError')
  } finally {
    saving.value = false
  }
}

const showDelete = ref(false)
async function removeContainer() {
  if (!editingId.value) return
  showDelete.value = false
  saving.value = true
  try {
    await api.del(`/containers/${editingId.value}`)
    await load()
    showForm.value = false
  } catch (e) {
    toast(apiMessage(e, { 403: 'pots.noPermission' }, 'pots.deleteError'))
  } finally {
    saving.value = false
  }
}

// inline-edit a container's notes (NotesBox)
async function saveNotes(c, v) {
  try {
    await api.patch(`/containers/${c.id}`, { notes: v || null })
    await load()
  } catch (e) {
    toast(apiMessage(e, { 403: 'pots.noPermission' }, 'pots.saveError'))
  }
}

// --- add (assign) an existing plant into a container ---
const showAP = ref(false)
const apContainer = ref(null)
const apStep = ref(1)
const apQ = ref('')
const apSel = ref(null)
const apDetail = ref(null)
const apForm = ref({ planted_at: '', notes: '' })
const apSaving = ref(false)
const apError = ref('')

// selectable = plants with no container; filtered by search.
const apAvailable = computed(() => {
  const s = apQ.value.trim().toLowerCase()
  return plants.value
    .filter((p) => !p.container)
    .filter((p) => !s || `${p.name || ''} ${p.species.common_name} ${p.species.latin_name || ''}`.toLowerCase().includes(s))
})
const apAlready = computed(() => (apContainer.value ? plantsIn(apContainer.value.id) : []))

function openAddPlant(c) {
  apContainer.value = c
  apStep.value = 1
  apQ.value = ''
  apSel.value = null
  apDetail.value = null
  apError.value = ''
  showAP.value = true
}

async function apContinue() {
  if (!apSel.value) return
  apStep.value = 2
  apDetail.value = null
  apForm.value = { planted_at: today(), notes: '' }
  try {
    const d = await api.get(`/plants/${apSel.value.id}`)
    apDetail.value = d
    apForm.value = { planted_at: d.planted_at || today(), notes: d.notes || '' }
  } catch { /* defaults stay */ }
}

// remove (unassign) a plant from its container — keeps the plant, clears container_id.
const showRemove = ref(false)
const removeTarget = ref(null)

function askRemove(p) {
  removeTarget.value = p
  showRemove.value = true
}

async function confirmRemove() {
  const p = removeTarget.value
  if (!p) return
  showRemove.value = false
  try {
    await api.patch(`/plants/${p.id}`, { container_id: null })
    await load()
  } catch (e) {
    toast(apiMessage(e, { 403: 'pots.noPermission' }, 'pots.removeError'))
  }
}

async function apSave() {
  if (!apSel.value || !apContainer.value) return
  apSaving.value = true
  apError.value = ''
  try {
    await api.patch(`/plants/${apSel.value.id}`, {
      container_id: apContainer.value.id,
      planted_at: apForm.value.planted_at || null,
      notes: apForm.value.notes.trim() || null,
    })
    await load()
    showAP.value = false
  } catch (e) {
    apError.value = apiMessage(e, { 403: 'pots.noPermission' }, 'plants.createError')
  } finally {
    apSaving.value = false
  }
}

// pot vs box icon
const I_POT = 'M6 8h12l-1 9a2 2 0 0 1-2 1.8H9A2 2 0 0 1 7 17L6 8zM5 8l1-3h12l1 3'
const I_BOX = 'M4 8h16v9a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V8zM3 5h18v3H3z'
const icon = (c) => (isBox(c) ? I_BOX : I_POT)
const leaf = 'M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 3 6 3 9a7 7 0 0 1-7 7h-4z'
</script>

<template>
  <div class="pots">
    <!-- toolbar -->
    <div class="pt-toolbar">
      <div class="pt-tabs">
        <button type="button" class="pt-tab" :class="{ 'is-on': tab === 'all' }" @click="tab = 'all'">{{ t('pots.filterAll') }} <span>{{ counts.all }}</span></button>
        <button type="button" class="pt-tab" :class="{ 'is-on': tab === 'pots' }" @click="tab = 'pots'">{{ t('pots.filterPots') }} <span>{{ counts.pots }}</span></button>
        <button type="button" class="pt-tab" :class="{ 'is-on': tab === 'boxes' }" @click="tab = 'boxes'">{{ t('pots.filterBoxes') }} <span>{{ counts.boxes }}</span></button>
        <button type="button" class="pt-tab" :class="{ 'is-on': tab === 'empty' }" @click="tab = 'empty'">{{ t('pots.filterEmpty') }} <span>{{ counts.empty }}</span></button>
      </div>
      <div class="pt-spacer"></div>
      <input v-model="q" class="wt-search" type="search" :placeholder="t('pots.searchPlaceholder')" />
      <button v-if="canWrite" type="button" class="wt-btn primary" @click="openCreate">
        <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14" /></svg>
        {{ t('pots.addContainer') }}
      </button>
    </div>
    <div class="pt-summary">{{ t('pots.statCapacity', { n: stats.capacity }) }} · {{ t('pots.statHoused', { n: stats.housed }) }} · {{ t('pots.statEmpty', { n: stats.empty }) }}</div>

    <div v-if="loading" class="pt-msg">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="pt-msg">{{ error }}</div>
    <div v-else-if="!shown.length" class="pt-msg">{{ containers.length ? t('pots.noMatch') : t('pots.noContainers') }}</div>

    <template v-else>
      <div class="pt-colhead">
        <span class="pt-col-c">{{ t('pots.colContainer') }}</span>
        <span class="pt-col-p">{{ t('pots.colPlants') }}</span>
        <span class="pt-col-s">{{ t('pots.colSize') }}</span>
        <span class="pt-col-z">{{ t('pots.colZone') }}</span>
      </div>

      <div v-for="c in shown" :key="c.id" :id="'container-' + c.id" class="pt-card" :class="{ 'is-open': openId === c.id }">
        <button type="button" class="pt-row" @click="toggle(c.id)">
          <span class="pt-ico"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="icon(c)" /></svg></span>
          <div class="pt-row-c">
            <div class="pt-name">{{ c.name }}</div>
            <div class="pt-sub">{{ [tEnum('containerType', c.container_type), materialName(c.material)].filter(Boolean).join(' · ') }}</div>
          </div>
          <div class="pt-row-p">
            <template v-if="plantsIn(c.id).length">
              <span v-for="p in plantsIn(c.id)" :key="p.id" class="wt-chip leaf">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path :d="leaf" /></svg>
                {{ p.name || p.species.common_name }}
              </span>
            </template>
            <span v-else class="pt-empty">{{ t('pots.empty') }}</span>
          </div>
          <div class="pt-row-s">{{ sizeVol(c) || '—' }}</div>
          <div class="pt-row-z">
            <span v-if="c.watering_zone_id" class="pt-zone" :title="t('pots.comingSoon')">
              <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2 3 7l9 5 9-5-9-5zM3 12l9 5 9-5M3 17l9 5 9-5" /></svg>
              {{ t('pots.zone') }}
            </span>
            <span v-else class="pt-zone-none">—</span>
          </div>
          <svg class="pt-chev" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6" /></svg>
        </button>

        <!-- expanded detail -->
        <div v-if="openId === c.id" class="pt-detail">
          <div class="pt-facts">
            <div class="pt-fact"><span class="l">{{ t('pots.material') }}</span><span class="v">{{ materialName(c.material) || '—' }}</span></div>
            <div class="pt-fact"><span class="l">{{ t('pots.dimensions') }}</span><span class="v">{{ dims(c) || '—' }}</span></div>
            <div class="pt-fact"><span class="l">{{ t('pots.soilVolume') }}</span><span class="v">{{ c.volume_liters != null ? c.volume_liters + ' L' : '—' }}</span></div>
            <div class="pt-fact"><span class="l">{{ t('pots.soilMix') }}</span><span class="v">{{ c.soil_mix ? c.soil_mix.name : '—' }}</span></div>
            <div class="pt-fact"><span class="l">{{ t('pots.drainage') }}</span><span class="v">{{ c.has_drainage == null ? '—' : c.has_drainage ? t('pots.yes') : t('pots.no') }}</span></div>
          </div>

          <div class="pt-planted-h">{{ t('pots.plantedHere') }} <span>{{ plantsIn(c.id).length }}</span></div>
          <div v-if="plantsIn(c.id).length" class="pt-plist">
            <div v-for="p in plantsIn(c.id)" :key="p.id" class="pt-pl">
              <span class="pt-pl-ico"><svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="leaf" /></svg></span>
              <span class="pt-pl-n">{{ p.name || p.species.common_name }}</span>
              <span v-if="p.species.latin_name" class="pt-pl-latin">{{ p.species.latin_name }}</span>
              <span class="pt-spacer"></span>
              <span class="wt-chip leaf">{{ tEnum('status', p.status) }}</span>
              <HealthBadge :status="p.health_status" />
              <span class="pt-pl-since">{{ p.planted_at ? t('pots.since', { date: fmtDay(p.planted_at) }) : '' }}</span>
            </div>
          </div>
          <div v-else class="pt-pl-empty">{{ t('pots.emptyHint') }}</div>

          <NotesBox :text="c.notes || ''" :editable="canWrite" @save="(v) => saveNotes(c, v)" />

          <div class="pt-foot">
            <!-- ponytail: location + zone link are MOCK — no location/zone models yet (see docs/frontend-todo.md). -->
            <span v-if="c.watering_zone_id" class="pt-foot-link is-mock" :title="t('pots.comingSoon')">
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2 3 7l9 5 9-5-9-5zM3 12l9 5 9-5M3 17l9 5 9-5" /></svg>
              {{ t('pots.wateringZone') }} →
            </span>
            <span class="pt-spacer"></span>
            <template v-if="canWrite">
              <button type="button" class="wt-btn ghost" @click="openAddPlant(c)">
                <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M4 12h16M4 17h10" /></svg>
                {{ t('pots.managePlants') }}
              </button>
              <button type="button" class="wt-btn ghost" @click="openEdit(c)">
                <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z" /></svg>
                {{ t('pots.editContainer') }}
              </button>
            </template>
          </div>
        </div>
      </div>
    </template>
  </div>

  <!-- create / edit container modal -->
  <div v-if="showForm && form" class="wt-modal-overlay" @click.self="!saving && (showForm = false)">
    <div class="cf-modal">
      <div class="imp-head">
        <span class="imp-head-ico">
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="I_POT" /></svg>
        </span>
        <div>
          <div class="imp-title">{{ editingId ? t('pots.editContainer') : t('pots.addContainer') }}</div>
          <div v-if="editingId" class="imp-sub">{{ form.name }}<template v-if="form.container_type"> · {{ tEnum('containerType', form.container_type) }}</template></div>
        </div>
        <button type="button" class="wt-modal-x" :title="t('common.close')" @click="showForm = false">×</button>
      </div>

      <div class="cf-body">
        <!-- name -->
        <div class="cf-field"><label>{{ t('pots.fName') }}</label><input v-model="form.name" class="cf-input" /></div>

        <hr class="cf-rule" />

        <!-- container type cards (shape selector shares the header row) -->
        <div class="cf-typehead">
          <div class="cf-sec">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path :d="I_POT" /></svg>
            {{ t('pots.secType') }}
          </div>
          <div class="wt-seg" :title="t('pots.shape')">
            <button type="button" :class="{ 'is-on': form.shape === 'round' }" @click="form.shape = 'round'; form.volumeManual = false">{{ t('pots.shapeRound') }}</button>
            <button type="button" :class="{ 'is-on': form.shape === 'rect' }" @click="form.shape = 'rect'; form.volumeManual = false">{{ t('pots.shapeRect') }}</button>
          </div>
        </div>
        <div class="cf-types">
          <button v-for="[val, sh] in TYPE_CARDS" :key="val" type="button" class="cf-type" :class="{ 'is-sel': form.container_type === val }" @click="pickType(val, sh)">
            <span class="cf-type-ico"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="val === 'balcony_box' || val === 'raised_bed' || val === 'greenhouse_bed' || val === 'outdoor_bed' ? I_BOX : I_POT" /></svg></span>
            <span class="cf-type-main">
              <span class="cf-type-n">{{ tEnum('containerType', val) }}</span>
              <span class="cf-type-d">{{ t('pots.typeDesc.' + val) }}</span>
            </span>
            <svg v-if="form.container_type === val" class="cf-type-check" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12l5 5 9-10" /></svg>
          </button>
        </div>

        <hr class="cf-rule" />

        <!-- material chips -->
        <div class="cf-sec">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3h6M10 3v6L5.5 17A2 2 0 0 0 7.3 20h9.4a2 2 0 0 0 1.8-3L14 9V3" /></svg>
          {{ t('pots.secMaterial') }}
        </div>
        <div class="cf-chips">
          <button v-for="m in MATERIALS" :key="m" type="button" class="cf-chip" :class="{ 'is-on': materialOn(m) }" @click="pickMaterial(m)">{{ materialName(m) }}</button>
        </div>

        <hr class="cf-rule" />

        <!-- dimensions + auto volume -->
        <div class="cf-sec">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7h18M7 3v18M3 17h18" /></svg>
          {{ t('pots.secDimensions') }}
        </div>
        <div class="cf-dims">
          <div class="cf-field"><label>{{ t('pots.fWidth') }}</label><input v-model="form.width_cm" class="cf-input" type="number" min="0" @input="form.volumeManual = false" /></div>
          <div class="cf-field"><label>{{ t('pots.fDepth') }}</label><input v-model="form.length_cm" class="cf-input" type="number" min="0" @input="form.volumeManual = false" /></div>
          <div class="cf-field"><label>{{ t('pots.fHeight') }}</label><input v-model="form.height_cm" class="cf-input" type="number" min="0" @input="form.volumeManual = false" /></div>
          <div class="cf-field">
            <label>{{ t('pots.fVolumeShort') }}<span v-if="!form.volumeManual && autoVolume != null" class="cf-auto">{{ t('pots.auto') }}</span></label>
            <div class="cf-vol">
              <input v-model="form.volume_liters" class="cf-input" type="number" step="0.1" min="0" @input="form.volumeManual = true" />
              <span class="cf-vol-u">L</span>
            </div>
          </div>
        </div>

        <hr class="cf-rule" />

        <!-- soil + drainage -->
        <div class="cf-two">
          <div class="cf-field">
            <div class="cf-sec sm"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="leaf" /></svg>{{ t('pots.secSoil') }} <span class="cf-opt">{{ t('plants.optional') }}</span></div>
            <div class="cf-soilrow">
              <SelectInput v-model="form.soil_mix_id" class="cf-input cf-select">
                <option value="">{{ t('pots.noSoil') }}</option>
                <option v-for="s in soils" :key="s.id" :value="s.id">{{ s.name }}</option>
              </SelectInput>
              <button v-if="form.soil_mix_id" type="button" class="cf-soilbtn" :title="t('soil.editTitle')" @click="editSoil">
                <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z" /></svg>
              </button>
              <button type="button" class="cf-soilbtn" :title="t('soil.newTitle')" @click="newSoil">
                <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14" /></svg>
              </button>
            </div>
          </div>
          <div class="cf-field">
            <div class="cf-sec sm"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3s5.5 5.3 5.5 9.2A5.5 5.5 0 0 1 12 18a5.5 5.5 0 0 1-5.5-5.8C6.5 8.3 12 3 12 3z" /></svg>{{ t('pots.secDrainage') }}</div>
            <button type="button" class="cf-toggle" @click="form.has_drainage = !form.has_drainage">
              <span>{{ form.has_drainage ? t('pots.yes') : t('pots.no') }}</span>
              <span class="cf-switch" :class="{ 'is-on': form.has_drainage }"><span class="cf-knob"></span></span>
            </button>
          </div>
        </div>

        <hr class="cf-rule" />

        <!-- location + zone (MOCK — no models yet, see docs/frontend-todo.md) -->
        <div class="cf-field">
          <div class="cf-sec sm"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s-7-5.6-7-11a7 7 0 0 1 14 0c0 5.4-7 11-7 11z" /><circle cx="12" cy="10" r="2.4" /></svg>{{ t('pots.secLocation') }} <span class="cf-opt">{{ t('plants.optional') }}</span></div>
          <input class="cf-input" :placeholder="t('pots.comingSoon')" disabled />
        </div>
        <div class="cf-field">
          <div class="cf-sec sm"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2 3 7l9 5 9-5-9-5zM3 12l9 5 9-5M3 17l9 5 9-5" /></svg>{{ t('pots.secZone') }} <span class="cf-opt">{{ t('plants.optional') }}</span></div>
          <input class="cf-input" :placeholder="t('pots.comingSoon')" disabled />
        </div>

        <hr class="cf-rule" />

        <!-- notes -->
        <div class="cf-field">
          <div class="cf-sec sm"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5h16v14H4zM8 9h8M8 13h5" /></svg>{{ t('pots.secNotes') }} <span class="cf-opt">{{ t('plants.optional') }}</span></div>
          <textarea v-model="form.notes" class="cf-input cf-textarea" rows="3"></textarea>
        </div>

        <div v-if="formError" class="imp-msg">{{ formError }}</div>
      </div>

      <div class="imp-foot">
        <button v-if="editingId" type="button" class="cf-del" :disabled="saving" @click="showDelete = true">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 6l12 12M18 6L6 18" /></svg>
          {{ t('pots.deleteContainer') }}
        </button>
        <div class="pt-spacer"></div>
        <span class="cf-dirty">{{ formDirty ? t('pots.unsaved') : t('pots.noChanges') }}</span>
        <button type="button" class="wt-btn ghost" @click="showForm = false">{{ t('common.cancel') }}</button>
        <button type="button" class="wt-btn primary" :disabled="!form.name.trim() || saving || (editingId && !formDirty)" @click="saveForm">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12l5 5 9-10" /></svg>
          {{ saving ? t('pots.saving') : editingId ? t('pots.save') : t('pots.addContainer') }}
        </button>
      </div>
    </div>
  </div>

  <!-- Add-plant-to-container wizard (step 1: pick an unpotted plant · step 2: confirm) -->
  <div v-if="showAP && apContainer" class="wt-modal-overlay" @click.self="!apSaving && (showAP = false)">
    <div class="ap-modal">
      <div class="imp-head">
        <span class="imp-head-ico">
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="leaf" /></svg>
        </span>
        <div>
          <div class="imp-title">{{ t('pots.managePlants') }}</div>
          <div class="imp-sub">{{ apStep === 1 ? t('pots.apStep1') : t('pots.apStep2') }} · <span class="ap-crumb">{{ apContainer.name }}</span></div>
        </div>
        <button type="button" class="wt-modal-x" :title="t('common.close')" @click="showAP = false">×</button>
      </div>

      <div class="ap-steps"><span class="is-on"></span><span :class="{ 'is-on': apStep === 2 }"></span></div>

      <!-- STEP 1 -->
      <div v-if="apStep === 1" class="ap-body">
        <div class="imp-search ap-search">
          <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7" /><path d="M21 21l-4-4" /></svg>
          <input v-model="apQ" type="search" :placeholder="t('pots.apSearch')" />
        </div>

        <div class="ap-sec">{{ t('pots.apMyPlants') }} · {{ apAvailable.length }} {{ t('pots.apAvailable') }}</div>
        <div v-if="apAvailable.length" class="ap-list">
          <button v-for="p in apAvailable" :key="p.id" type="button" class="ap-row" :class="{ 'is-sel': apSel && apSel.id === p.id }" @click="apSel = p">
            <span class="ap-row-ico"><svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="leaf" /></svg></span>
            <div class="ap-row-main">
              <div class="ap-row-h"><span class="ap-row-n">{{ p.name || p.species.common_name }}</span><span class="ap-row-sub">{{ p.species.common_name }}<template v-if="p.species.latin_name"> · {{ p.species.latin_name }}</template></span></div>
              <span class="ap-row-pot"><svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="I_POT" /></svg></span>
            </div>
            <span class="wt-chip leaf">{{ tEnum('status', p.status) }}</span>
            <HealthBadge :status="p.health_status" />
          </button>
        </div>
        <div v-else class="ap-empty">{{ t('pots.apNoneAvail') }}</div>

        <template v-if="apAlready.length">
          <div class="ap-sec">{{ t('pots.apAlreadyIn', { name: apContainer.name }) }}</div>
          <div class="ap-list">
            <div v-for="p in apAlready" :key="p.id" class="ap-row is-in">
              <span class="ap-row-ico"><svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="leaf" /></svg></span>
              <div class="ap-row-main">
                <div class="ap-row-h"><span class="ap-row-n">{{ p.name || p.species.common_name }}</span><span class="ap-row-sub">{{ p.species.common_name }}</span></div>
                <span class="ap-row-loc"><svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="I_POT" /></svg>{{ apContainer.name }}</span>
              </div>
              <span class="wt-chip leaf">{{ tEnum('status', p.status) }}</span>
              <HealthBadge :status="p.health_status" />
              <button type="button" class="ap-remove" :title="t('pots.removeFromContainer')" @click="askRemove(p)">
                <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 6l12 12M18 6L6 18" /></svg>
              </button>
            </div>
          </div>
        </template>
      </div>

      <!-- STEP 2 -->
      <div v-else class="ap-body">
        <div class="ap-summary">
          <span class="ap-sum-ico"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="leaf" /></svg></span>
          <div class="ap-sum-main">
            <div class="ap-sum-n">{{ apSel.name || apSel.species.common_name }}</div>
            <div class="ap-row-sub">{{ apSel.species.common_name }}<template v-if="apSel.species.latin_name"> · {{ apSel.species.latin_name }}</template></div>
          </div>
          <div class="ap-sum-meta">
            <span class="ap-sum-status">{{ tEnum('status', apSel.status) }}</span>
            <HealthBadge :status="apSel.health_status" />
          </div>
        </div>

        <!-- date planted (editable) · harvest · zone -->
        <div class="ap-facts">
          <div class="ap-fact"><span class="l">{{ t('pots.apDatePlanted') }}</span><input v-model="apForm.planted_at" class="ap-date" type="date" /></div>
          <div class="ap-fact"><span class="l">{{ t('pots.harvest') }}</span><span class="v">{{ apDetail ? fmtHarvest(apDetail.expected_harvest_start, apDetail.expected_harvest_end) : '—' }}</span></div>
          <div class="ap-fact is-mock"><span class="l">{{ t('pots.zone') }}</span><span class="v">—</span></div>
        </div>

        <div class="ap-field">
          <label>{{ t('pots.secNotes') }} <span class="cf-opt">{{ t('plants.optional') }}</span></label>
          <textarea v-model="apForm.notes" class="cf-input cf-textarea" rows="3" :placeholder="t('pots.apNotesPlaceholder')"></textarea>
        </div>

        <div v-if="apError" class="imp-msg">{{ apError }}</div>
      </div>

      <div class="imp-foot">
        <button v-if="apStep === 2" type="button" class="wt-btn ghost" @click="apStep = 1">← {{ t('plants.back') }}</button>
        <button v-else type="button" class="wt-btn ghost" @click="showAP = false">{{ t('common.cancel') }}</button>
        <div class="pt-spacer"></div>
        <template v-if="apStep === 1">
          <span v-if="!apSel" class="cf-dirty">{{ t('pots.apSelectToContinue') }}</span>
          <button type="button" class="wt-btn primary" :disabled="!apSel" @click="apContinue">{{ t('plants.continue') }} →</button>
        </template>
        <button v-else type="button" class="wt-btn primary" :disabled="apSaving" @click="apSave">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12l5 5 9-10" /></svg>
          {{ apSaving ? t('pots.saving') : t('pots.apAddTo', { name: apContainer.name }) }}
        </button>
      </div>
    </div>
  </div>

  <!-- Soil-mix editor (launched from the container form) -->
  <SoilMixModal v-if="showSoil" :mix="soilTarget"
    @saved="onSoilSaved" @deleted="onSoilDeleted" @close="showSoil = false" />

  <!-- Delete-container confirmation -->
  <ConfirmDialog v-if="showDelete"
    :title="t('pots.deleteTitle')"
    :text="t('pots.deleteText', { name: containers.find((c) => c.id === editingId)?.name })"
    :confirm-label="t('common.delete')"
    @confirm="removeContainer" @cancel="showDelete = false" />

  <!-- Remove-from-container confirmation -->
  <ConfirmDialog v-if="showRemove" icon="x"
    :title="t('pots.removeTitle')"
    :text="t('pots.removeText', { plant: removeTarget && (removeTarget.name || removeTarget.species.common_name), container: apContainer && apContainer.name })"
    :confirm-label="t('pots.remove')"
    @confirm="confirmRemove" @cancel="showRemove = false" />
</template>

<style scoped src="./PotsView.css"></style>
