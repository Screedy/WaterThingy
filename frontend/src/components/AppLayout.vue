<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import { storeToRefs } from 'pinia'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useAuthStore } from '@/stores/auth'
import { useGardenStore } from '@/stores/garden'
import { api } from '@/lib/api'
import { fetchWeather, wmo } from '@/lib/weather'
import { initials as toInitials } from '@/lib/format'
import { useEscToClose } from '@/lib/useEscToClose'
import BrandMark from './BrandMark.vue'
import SettingsModal from './SettingsModal.vue'
import WeatherPanel from './WeatherPanel.vue'
import NewGardenModal from './NewGardenModal.vue'
import { toast } from '@/lib/toast'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const gardenStore = useGardenStore()
const { t } = useI18n()

// --- gardens (switcher) — state lives in stores/garden.js, shared with the domain views
// (Plants/Pots/Soil), which read `canWrite` to gate their add/edit buttons for viewers. ---
const { gardens, activeGarden, loaded: gardensLoaded } = storeToRefs(gardenStore)
const garden = computed(() => activeGarden.value?.name || 'WaterThing')

// Browser tab title = the garden currently being viewed (this shell is mounted for every
// authed page, so it's the single place that needs to own the title while logged in).
watch(garden, (name) => { document.title = name }, { immediate: true })

// Pages mount once the active garden is known; otherwise the :key change below would mount
// them twice and drop a ?open= deep link.
const gardensReady = ref(false)
async function loadGardens() {
  await gardenStore.load()
  gardensReady.value = true
  loadWeather()
}
function selectGarden(id) {
  gardenStore.select(id)
  menu.value = null
  loadWeather(true)
}

// --- weather (Open-Meteo, browser-direct; see lib/weather.js) ---
const weather = ref(null)
const weatherAt = ref(0) // epoch ms of the data we're showing (cache hit or fresh fetch)
const weatherBusy = ref(false)
const weatherCond = computed(() => (weather.value ? wmo(weather.value.current.weather_code)[1] : ''))

// ponytail: 10-min localStorage cache so navigating/refreshing doesn't hammer Open-Meteo.
const WEATHER_TTL = 10 * 60 * 1000
async function loadWeather(force = false) {
  const g = activeGarden.value
  if (!g) { weather.value = null; return }
  weatherBusy.value = true
  try {
    const key = g.weather_location || g.timezone || ''
    const cached = JSON.parse(localStorage.getItem('wt-weather') || 'null')
    if (!force && cached && cached.key === key && Date.now() - cached.at < WEATHER_TTL) {
      weather.value = cached.data
      weatherAt.value = cached.at
    } else {
      weather.value = await fetchWeather(key)
      weatherAt.value = Date.now()
      localStorage.setItem('wt-weather', JSON.stringify({ key, at: weatherAt.value, data: weather.value }))
    }
  } catch {
    weather.value = null // hide the chip if location/weather can't be resolved
  } finally {
    weatherBusy.value = false
  }
}
onMounted(loadGardens)

// [labelKey, path, icon-path].
const nav = [
  ['nav.dashboard', '/', 'M3 11.5 12 4l9 7.5M5.5 10v9.5h13V10'],
  ['nav.plants', '/plants', 'M12 3.2C12 3.2 6.4 9 6.4 13.4a5.6 5.6 0 0 0 11.2 0C17.6 9 12 3.2 12 3.2z'],
  ['nav.pots', '/pots', 'M5 8h14l-1.4 10.5a2 2 0 0 1-2 1.7H8.4a2 2 0 0 1-2-1.7L5 8zM4 7.5 5 5h14l1 2.5'],
  ['nav.soil', '/soil', 'M3 12l9 5 9-5M3 7l9 5 9-5M3 17l9 5 9-5'],
]

function isActive(path) {
  return path === '/' ? route.path === '/' : route.path.startsWith(path)
}

// TODO: no notification backend yet — flip when notifications are wired.
const hasUnread = false

const I_gear = 'M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z'

const menu = ref(null) // 'garden' | 'weather' | 'search' | 'bell' | 'user' | null
// Closes whichever topbar popup is open. Search additionally blurs itself via its own
// keydown.esc on the input (see template) — this covers the button-toggled ones.
useEscToClose(() => { menu.value = null })
const showSettings = ref(false)
const showNewGarden = ref(false)

function onGardenCreated(g) {
  showNewGarden.value = false
  toast(t('garden.created'), { type: 'success' })
  gardens.value.push(g)
  selectGarden(g.id)
}
const dark = ref(localStorage.getItem('wt-dark') === '1')
const initials = computed(() => toInitials(auth.user?.display_name || auth.user?.email))

watch(dark, (v) => localStorage.setItem('wt-dark', v ? '1' : '0'))

function toggleMenu(which) {
  menu.value = menu.value === which ? null : which
}
function onDocClick(e) {
  // search closes itself via blur (onSearchBlur) — its box grows/reflows on focus, which can
  // make this generic "outside" check misfire against the moving target mid-click.
  if (e.target.closest('.wt-search-wrap')) return
  if (!e.target.closest('.wt-pop-anchor')) menu.value = null
}
watch(menu, (open) => {
  if (open) document.addEventListener('click', onDocClick)
  else document.removeEventListener('click', onDocClick)
})
onBeforeUnmount(() => document.removeEventListener('click', onDocClick))

// --- global search — client-side over already-fetched garden data (plants/containers/soil
// mixes are small per-garden lists; no new backend endpoint needed). Fetched on every
// focus, so new items show up, then filtered reactively as the query changes. ---
const searchQuery = ref('')
const searchPlants = ref([])
const searchContainers = ref([])
const searchMixes = ref([])

async function openSearch() {
  menu.value = 'search'
  return openSearchLoad()
}
// ponytail: the search box grows via CSS on focus, which reflows the header mid-click.
// A generic document-click "outside" check can misfire against that moving target, so
// closing search relies on native blur instead — and the results panel gets
// @mousedown.prevent so clicking a result doesn't blur the input before its click lands.
function onSearchBlur() {
  if (menu.value === 'search') menu.value = null
}
async function openSearchLoad() {
  const gardenId = activeGarden.value?.id
  try {
    const [plants, containers, mixes] = await Promise.all([
      api.get('/plants'), api.get('/containers'), api.get('/soil-mixes'),
    ])
    if (gardenId !== activeGarden.value?.id) return // switched gardens meanwhile
    searchPlants.value = plants
    searchContainers.value = containers
    searchMixes.value = mixes
  } catch { /* keep the previous results; retried on next focus */ }
}
watch(() => activeGarden.value?.id, () => {
  searchPlants.value = []
  searchContainers.value = []
  searchMixes.value = []
})

const searchResults = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  if (!q) return { plants: [], containers: [], mixes: [] }
  const hit = (s) => (s || '').toLowerCase().includes(q)
  return {
    plants: searchPlants.value.filter((p) => hit(p.name) || hit(p.species?.common_name)).slice(0, 6),
    containers: searchContainers.value.filter((c) => hit(c.name)).slice(0, 6),
    mixes: searchMixes.value.filter((m) => hit(m.name)).slice(0, 6),
  }
})
const hasSearchResults = computed(() =>
  searchResults.value.plants.length || searchResults.value.containers.length || searchResults.value.mixes.length,
)

function goToResult(routeName, id) {
  menu.value = null
  searchQuery.value = ''
  router.push({ name: routeName, query: { open: id } })
}
function selectFirstResult() {
  const r = searchResults.value
  if (r.plants[0]) goToResult('plants', r.plants[0].id)
  else if (r.containers[0]) goToResult('pots', r.containers[0].id)
  else if (r.mixes[0]) goToResult('soil', r.mixes[0].id)
}

async function logout() {
  await auth.logout()
  router.replace({ name: 'login' })
}
</script>

<template>
  <div class="wt-app" :class="{ 'is-dark': dark }">
    <aside class="wt-side">
      <div class="wt-brand">
        <span class="wt-brand-mark"><BrandMark :size="22" /></span>
        <div class="wt-pop-anchor">
          <div class="wt-brand-name">WaterThing</div>
          <button type="button" class="wt-gswitch" :class="{ 'is-open': menu === 'garden' }" @click="toggleMenu('garden')">
            <span class="wt-gswitch-name">{{ garden }}</span>
            <svg viewBox="0 0 24 24" width="11" height="11" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
              <path d="M6 9l6 6 6-6" />
            </svg>
          </button>
          <div v-if="menu === 'garden'" class="wt-gswitch-menu">
            <div class="wt-gswitch-label">{{ t('nav.garden') }}</div>
            <button v-for="g in gardens" :key="g.id" type="button" class="wt-gswitch-item"
              :class="{ 'is-on': g.id === activeGarden?.id }" @click="selectGarden(g.id)">
              <div>
                <div class="n">{{ g.name }}</div>
                <div v-if="g.garden_type" class="s">{{ t('garden.types.' + g.garden_type) }}</div>
              </div>
              <svg v-if="g.id === activeGarden?.id" class="check" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
                <path d="M5 12l5 5 9-10" />
              </svg>
            </button>
            <button type="button" class="wt-gswitch-add" @click="showNewGarden = true; menu = null">
              <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M12 5v14M5 12h14" /></svg>
              {{ t('account.newGarden') }}
            </button>
          </div>
        </div>
      </div>

      <div class="wt-navlabel">{{ t('nav.garden') }}</div>
      <nav class="wt-nav">
        <RouterLink v-for="[label, path, icon] in nav" :key="path" :to="path"
          class="wt-navitem" :class="{ 'is-active': isActive(path) }">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
            <path :d="icon" />
          </svg>
          <span class="label">{{ t(label) }}</span>
        </RouterLink>
      </nav>

      <div class="wt-side-foot">
        <button type="button" class="wt-navitem" @click="showSettings = true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
            <path :d="I_gear" />
            <circle cx="12" cy="12" r="3" />
          </svg>
          <span class="label">{{ t('nav.settings') }}</span>
        </button>
      </div>
    </aside>

    <div class="wt-main">
      <header class="wt-top">
        <div class="wt-top-title-block">
          <div class="wt-crumb">{{ garden }} <span>/</span> {{ route.meta.title ? t(route.meta.title) : 'WaterThing' }}</div>
          <div class="wt-top-title">{{ route.meta.title ? t(route.meta.title) : 'WaterThing' }}</div>
        </div>

        <!-- Search — client-side over plants/containers/soil mixes; picking a result opens
             that page with the item expanded (?open=<id>, read by each view). Fixed size,
             centered in its own grid column so it never grows/shifts anything else. -->
        <div class="wt-pop-anchor wt-search-wrap">
          <div class="wt-topsearch" :class="{ 'is-active': menu === 'search' }">
            <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7" /><path d="M21 21l-4-4" /></svg>
            <input v-model="searchQuery" type="search" :placeholder="t('search.placeholder')"
              @focus="openSearch" @blur="onSearchBlur" @keydown.esc="menu = null; $event.target.blur()" @keydown.enter.prevent="selectFirstResult" />
          </div>
          <div v-if="menu === 'search' && searchQuery.trim()" class="wt-search-panel" @mousedown.prevent>
            <template v-if="hasSearchResults">
              <div v-if="searchResults.plants.length" class="wt-search-group">
                <div class="wt-search-label">{{ t('nav.plants') }}</div>
                <button v-for="p in searchResults.plants" :key="p.id" type="button" class="wt-search-item" @click="goToResult('plants', p.id)">
                  <span class="n">{{ p.name || p.species.common_name }}</span>
                  <span class="s">{{ p.container?.name || '' }}</span>
                </button>
              </div>
              <div v-if="searchResults.containers.length" class="wt-search-group">
                <div class="wt-search-label">{{ t('nav.pots') }}</div>
                <button v-for="c in searchResults.containers" :key="c.id" type="button" class="wt-search-item" @click="goToResult('pots', c.id)">
                  <span class="n">{{ c.name }}</span>
                </button>
              </div>
              <div v-if="searchResults.mixes.length" class="wt-search-group">
                <div class="wt-search-label">{{ t('nav.soil') }}</div>
                <button v-for="m in searchResults.mixes" :key="m.id" type="button" class="wt-search-item" @click="goToResult('soil', m.id)">
                  <span class="n">{{ m.name }}</span>
                </button>
              </div>
            </template>
            <div v-else class="wt-search-empty">{{ t('search.noMatches') }}</div>
          </div>
        </div>

        <div class="wt-top-actions">
        <!-- Weather -->
        <div v-if="weather" class="wt-pop-anchor">
          <button type="button" class="wt-weather" :class="{ 'is-open': menu === 'weather' }" @click="toggleMenu('weather')">
            <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v1.5M5.6 5.6l1 1M3 12h1.5M5.6 18.4l1-1M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z" /></svg>
            <b>{{ Math.round(weather.current.temperature_2m) }}°C</b>
            <span class="wt-weather-cond">· {{ t('weather.cond.' + weatherCond) }}</span>
            <span class="wt-weather-dot"></span>
          </button>
          <WeatherPanel v-if="menu === 'weather'" :weather="weather" :garden-name="garden" :refreshing="weatherBusy"
            :updated-at="weatherAt" @close="menu = null" @refresh="loadWeather(true)" />
        </div>

        <!-- Notifications -->
        <div class="wt-pop-anchor">
          <button type="button" class="wt-iconbtn" :class="{ 'is-open': menu === 'bell' }"
            :title="t('account.notifications')" @click="toggleMenu('bell')">
            <svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
              <path d="M18 8a6 6 0 1 0-12 0c0 7-3 9-3 9h18s-3-2-3-9M13.7 21a2 2 0 0 1-3.4 0" />
            </svg>
            <span v-if="hasUnread" class="wt-notif-dot"></span>
          </button>
          <div v-if="menu === 'bell'" class="wt-notif-panel">
            <div class="wt-notif-head">{{ t('account.notifications') }}</div>
            <div class="wt-notif-empty">{{ t('account.notifEmpty') }}</div>
          </div>
        </div>

        <!-- Account -->
        <div class="wt-pop-anchor">
          <button type="button" class="wt-avatar" :title="t('account.account')" @click="toggleMenu('user')">{{ initials }}</button>
          <div v-if="menu === 'user'" class="wt-user-panel">
            <div class="wt-user-head">
              <span class="wt-user-head-avatar">{{ initials }}</span>
              <div>
                <div class="wt-user-name">{{ auth.user?.display_name }}</div>
                <div class="wt-user-email">{{ auth.user?.email }}</div>
              </div>
            </div>
            <div class="wt-user-section">
              <button type="button" class="wt-user-item" @click="showSettings = true; menu = null">
                <span class="wt-user-item-ico">
                  <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path :d="I_gear" /><circle cx="12" cy="12" r="3" /></svg>
                </span>
                {{ t('nav.settings') }}
              </button>
            </div>
            <div class="wt-user-section">
              <button type="button" class="wt-user-item" @click="dark = !dark">
                <span class="wt-user-item-ico">
                  <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" /></svg>
                </span>
                {{ t('account.darkMode') }}
                <span class="wt-user-toggle">
                  <span class="wt-toggle-track" :class="{ 'is-on': dark }"><span class="wt-toggle-thumb"></span></span>
                </span>
              </button>
            </div>
            <div class="wt-user-section">
              <button type="button" class="wt-user-item danger" @click="logout">
                <span class="wt-user-item-ico">
                  <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M16 17l5-5-5-5M21 12H9M12 19H5V5h7" /></svg>
                </span>
                {{ t('account.signOut') }}
              </button>
            </div>
          </div>
        </div>
        </div>
      </header>

      <main class="wt-content">
        <div v-if="gardensLoaded && !gardens.length" class="wt-nogarden">
          <div class="wt-nogarden-title">{{ t('garden.noneTitle') }}</div>
          <p>{{ t('garden.noneSub') }}</p>
          <button type="button" class="wt-btn primary" @click="showNewGarden = true">{{ t('garden.create') }}</button>
        </div>
        <RouterView v-else-if="gardensReady" :key="activeGarden?.id" />
      </main>
    </div>

    <SettingsModal v-if="showSettings" @close="showSettings = false" @saved="loadGardens" />
    <NewGardenModal v-if="showNewGarden" @created="onGardenCreated" @close="showNewGarden = false" />
  </div>
</template>

<style scoped src="./AppLayout.css"></style>
