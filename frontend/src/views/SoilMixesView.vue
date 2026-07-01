<script setup>
import { ref, computed, onMounted, watch, nextTick } from 'vue'
import { storeToRefs } from 'pinia'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { api } from '@/lib/api'
import { toast } from '@/lib/toast'
import { tEnum } from '@/lib/format'
import { apiMessage } from '@/lib/errors'
import NotesBox from '@/components/NotesBox.vue'
import SoilMixModal from '@/components/SoilMixModal.vue'
import { useGardenStore } from '@/stores/garden'

const { t } = useI18n()
const { canWrite } = storeToRefs(useGardenStore())
const route = useRoute()
const router = useRouter()
const COLORS = ['var(--accent)', '#5b9bd5', '#e0a458', '#9b7fd4', '#5fb89a', '#d57f9b']

const mixes = ref([])
const containers = ref([])
const loading = ref(true)
const error = ref('')
const openId = ref(null)
const tab = ref('all')
const q = ref('')

onMounted(async () => {
  await load()
  openFromQuery()
})
// Deep-link from the top-bar search: /soil?open=<mix-id>.
watch(() => route.query.open, (id) => { if (id) openFromQuery() })

function openFromQuery() {
  const id = route.query.open
  if (!id || !mixes.value.some((m) => m.id === id)) return
  tab.value = 'all'
  q.value = ''
  openId.value = id
  const { open, ...rest } = route.query
  router.replace({ query: rest })
  nextTick(() => document.getElementById('mix-' + id)?.scrollIntoView({ behavior: 'smooth', block: 'center' }))
}
async function load() {
  loading.value = true
  try {
    const [m, c] = await Promise.all([api.get('/soil-mixes'), api.get('/containers')])
    mixes.value = m
    containers.value = c
  } catch {
    error.value = t('soil.couldNotLoad')
  } finally {
    loading.value = false
  }
}

const usage = (id) => containers.value.filter((c) => c.soil_mix && c.soil_mix.id === id)
const base = (mix) => (mix.composition && mix.composition[0] ? mix.composition[0].name : '')
function subtitle(mix) {
  if (mix.category === 'custom') return base(mix) || (mix.composition?.length ? '' : '—')
  return [mix.description, mix.brand].filter(Boolean).join(' · ') || base(mix) || '—'
}

const counts = computed(() => ({
  all: mixes.value.length,
  custom: mixes.value.filter((m) => m.category === 'custom').length,
  store_bought: mixes.value.filter((m) => m.category === 'store_bought').length,
  amended: mixes.value.filter((m) => m.category === 'amended').length,
  unused: mixes.value.filter((m) => !usage(m.id).length).length,
}))
const stats = computed(() => ({
  total: mixes.value.length,
  inUse: mixes.value.filter((m) => usage(m.id).length).length,
  unused: counts.value.unused,
}))

function matchQ(m) {
  const s = q.value.trim().toLowerCase()
  if (!s) return true
  const comps = (m.composition || []).map((c) => c.name).join(' ')
  return `${m.name} ${m.brand || ''} ${m.description || ''} ${comps}`.toLowerCase().includes(s)
}
const shown = computed(() => {
  let list = mixes.value
  if (tab.value === 'unused') list = list.filter((m) => !usage(m.id).length)
  else if (tab.value !== 'all') list = list.filter((m) => m.category === tab.value)
  return list.filter(matchQ)
})

const toggle = (id) => { openId.value = openId.value === id ? null : id }

// --- editor modal ---
const showModal = ref(false)
const target = ref(null)
function openCreate() { target.value = null; showModal.value = true }
function openEdit(mix) { target.value = mix; showModal.value = true }
async function onSaved() { showModal.value = false; await load() }
function onDeleted(id) { showModal.value = false; mixes.value = mixes.value.filter((m) => m.id !== id); if (openId.value === id) openId.value = null }

async function saveNotes(mix, v) {
  try {
    await api.patch(`/soil-mixes/${mix.id}`, { notes: v || null })
    await load()
  } catch (e) {
    toast(apiMessage(e, { 403: 'pots.noPermission' }, 'soil.saveError'))
  }
}

const phText = (m) => (m.ph_min != null || m.ph_max != null ? [m.ph_min, m.ph_max].filter((x) => x != null).join('–') : '—')
const I_POT = 'M6 8h12l-1 9a2 2 0 0 1-2 1.8H9A2 2 0 0 1 7 17L6 8zM5 8l1-3h12l1 3'
</script>

<template>
  <div class="sx">
    <div class="sx-toolbar">
      <div class="wt-tabs">
        <button type="button" class="wt-tab" :class="{ 'is-on': tab === 'all' }" @click="tab = 'all'">{{ t('soil.filterAll') }} <span>{{ counts.all }}</span></button>
        <button type="button" class="wt-tab" :class="{ 'is-on': tab === 'custom' }" @click="tab = 'custom'">{{ tEnum('soilCategory', 'custom') }} <span>{{ counts.custom }}</span></button>
        <button type="button" class="wt-tab" :class="{ 'is-on': tab === 'store_bought' }" @click="tab = 'store_bought'">{{ tEnum('soilCategory', 'store_bought') }} <span>{{ counts.store_bought }}</span></button>
        <button type="button" class="wt-tab" :class="{ 'is-on': tab === 'amended' }" @click="tab = 'amended'">{{ tEnum('soilCategory', 'amended') }} <span>{{ counts.amended }}</span></button>
        <button type="button" class="wt-tab" :class="{ 'is-on': tab === 'unused' }" @click="tab = 'unused'">{{ t('soil.filterUnused') }} <span>{{ counts.unused }}</span></button>
      </div>
      <div class="sx-spacer"></div>
      <input v-model="q" class="wt-search" type="search" :placeholder="t('soil.searchPlaceholder')" />
      <button v-if="canWrite" type="button" class="wt-btn primary" @click="openCreate">
        <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 5v14M5 12h14" /></svg>
        {{ t('soil.addMix') }}
      </button>
    </div>
    <div class="sx-summary">{{ t('soil.statMixes', { n: stats.total }) }} · {{ t('soil.statInUse', { n: stats.inUse }) }} · {{ t('soil.statUnused', { n: stats.unused }) }}</div>

    <div v-if="loading" class="sx-msg">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="sx-msg">{{ error }}</div>
    <div v-else-if="!shown.length" class="sx-msg">{{ mixes.length ? t('soil.noMatch') : t('soil.noMixes') }}</div>

    <template v-else>
      <div class="sx-colhead">
        <span class="sx-col-m">{{ t('soil.colMix') }}</span>
        <span class="sx-col-c">{{ t('soil.colCategory') }}</span>
        <span class="sx-col-u">{{ t('soil.colContainers') }}</span>
        <span class="sx-col-d">{{ t('soil.colDrainage') }}</span>
      </div>

      <div v-for="m in shown" :key="m.id" :id="'mix-' + m.id" class="sx-card" :class="{ 'is-open': openId === m.id }">
        <button type="button" class="sx-row" @click="toggle(m.id)">
          <span class="sx-ico"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12l9 5 9-5M3 7l9 5 9-5M3 17l9 5 9-5" /></svg></span>
          <div class="sx-main">
            <div class="sx-name">{{ m.name }}</div>
            <div class="sx-sub">{{ subtitle(m) }}</div>
          </div>
          <div class="sx-cat-col"><span class="sx-cat" :class="'is-' + (m.category || 'none')">{{ m.category ? tEnum('soilCategory', m.category) : '—' }}</span></div>
          <div class="sx-use-col">
            <template v-if="usage(m.id).length">
              <span v-for="c in usage(m.id)" :key="c.id" class="wt-chip">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path :d="I_POT" /></svg>{{ c.name }}
              </span>
            </template>
            <span v-else class="sx-unused">{{ t('soil.unused') }}</span>
          </div>
          <div class="sx-drain-col">{{ m.drainage ? tEnum('drainage', m.drainage) : '—' }}</div>
          <svg class="sx-chev" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6" /></svg>
        </button>

        <div v-if="openId === m.id" class="sx-detail">
          <template v-if="m.composition && m.composition.length">
            <div class="sx-seclabel">{{ t('soil.composition') }}</div>
            <div class="sx-bar">
              <span v-for="(c, i) in m.composition" :key="i" class="sx-bar-seg" :style="{ width: (c.percent || 0) + '%', background: COLORS[i % COLORS.length] }"></span>
            </div>
            <div class="sx-legend">
              <span v-for="(c, i) in m.composition" :key="i" class="sx-leg"><span class="sx-dot" :style="{ background: COLORS[i % COLORS.length] }"></span>{{ c.name }} <b>{{ c.percent }}%</b></span>
            </div>
          </template>

          <div class="sx-facts">
            <div class="sx-fact"><span class="l">{{ t('soil.phRange') }}</span><span class="v">{{ phText(m) }}</span></div>
            <div class="sx-fact"><span class="l">{{ t('soil.drainage') }}</span><span class="v">{{ m.drainage ? tEnum('drainage', m.drainage) : '—' }}</span></div>
            <div class="sx-fact"><span class="l">{{ t('soil.base') }}</span>
              <a v-if="m.product_url" class="sx-link v" :href="m.product_url" target="_blank" rel="noopener noreferrer">{{ base(m) || m.brand || '—' }}</a>
              <span v-else class="v">{{ base(m) || '—' }}</span>
            </div>
            <div class="sx-fact"><span class="l">{{ t('soil.category') }}</span><span class="v">{{ m.category ? tEnum('soilCategory', m.category) : '—' }}</span></div>
          </div>

          <div class="sx-seclabel">{{ t('soil.containersUsing') }} <span class="sx-count">{{ usage(m.id).length }}</span></div>
          <div v-if="usage(m.id).length" class="sx-usechips">
            <span v-for="c in usage(m.id)" :key="c.id" class="wt-chip">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path :d="I_POT" /></svg>{{ c.name }}
            </span>
          </div>
          <div v-else class="sx-useempty">{{ t('soil.notUsed') }}</div>

          <NotesBox :text="m.notes || ''" :editable="canWrite" @save="(v) => saveNotes(m, v)" />

          <div v-if="canWrite" class="sx-foot">
            <button type="button" class="wt-btn ghost" @click="openEdit(m)">
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z" /></svg>
              {{ t('soil.editMix') }}
            </button>
          </div>
        </div>
      </div>
    </template>
  </div>

  <SoilMixModal v-if="showModal" :mix="target" @saved="onSaved" @deleted="onDeleted" @close="showModal = false" />
</template>

<style scoped src="./SoilMixesView.css"></style>
