<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { api } from '@/lib/api'
import { toast } from '@/lib/toast'
import { apiMessage } from '@/lib/errors'
import { useAuthStore } from '@/stores/auth'
import { languages, setLocale } from '@/i18n'

const emit = defineEmits(['close', 'saved'])

const { t, locale } = useI18n()
const router = useRouter()
const auth = useAuthStore()

// [key, labelKey, icon-path(s)]. Only 'general' is implemented for now.
const sections = [
  ['general', 'settings.general', 'M21 4H14M10 4H3M21 12H12M8 12H3M21 20H16M12 20H3M14 2v4M8 10v4M16 18v4'],
  ['profile', 'settings.navProfile', 'M20 21a8 8 0 0 0-16 0M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z'],
  ['notifications', 'settings.navNotifications', 'M18 8a6 6 0 1 0-12 0c0 7-3 9-3 9h18s-3-2-3-9M13.7 21a2 2 0 0 1-3.4 0'],
  ['users', 'settings.navUsers', 'M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM23 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8'],
  ['danger', 'settings.navDanger', 'M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0zM12 9v4M12 17h.01'],
]
const section = ref('general')
const sectionLabel = computed(() => sections.find((s) => s[0] === section.value)?.[1] || 'settings.general')

const timezones = (() => {
  try { return Intl.supportedValuesOf('timeZone') } catch { return ['UTC'] }
})()

const form = ref({ server_name: '', garden_name: '', timezone: 'UTC', weather_location: '', language: locale.value })
const loading = ref(true)
const saving = ref(false)

onMounted(async () => {
  try {
    const data = await api.get('/settings/general')
    form.value = {
      server_name: data.server_name || '',
      garden_name: data.garden_name || '',
      timezone: data.timezone || 'UTC',
      weather_location: data.weather_location || '',
      language: locale.value,
    }
  } catch { /* keep defaults */ } finally {
    loading.value = false
  }
})

async function save() {
  saving.value = true
  try {
    await api.patch('/settings/general', {
      server_name: form.value.server_name || null,
      garden_name: form.value.garden_name || null,
      timezone: form.value.timezone || null,
      weather_location: form.value.weather_location.trim() || null,
    })
    if (form.value.language !== locale.value) setLocale(form.value.language)
    emit('saved')
    toast(t('settings.saved'), { type: 'success' })
  } catch (e) {
    toast(apiMessage(e, { 403: 'edit.errNoPermission' }, 'settings.saveError'))
  } finally {
    saving.value = false
  }
}

async function logout() {
  await auth.logout()
  router.replace({ name: 'login' })
}
</script>

<template>
  <div class="wt-modal-overlay" @click.self="$emit('close')">
    <div class="set-modal">
      <!-- Left rail -->
      <aside class="set-side">
        <div class="set-brand">
          <span class="set-brand-mark">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="none">
              <path d="M12 3.2C12 3.2 6.4 9 6.4 13.4a5.6 5.6 0 0 0 11.2 0C17.6 9 12 3.2 12 3.2z" fill="rgba(255,255,255,.95)" />
              <path d="M12 18.2c0-3 .9-5.4 3.4-7" stroke="#047857" stroke-width="1.5" stroke-linecap="round" />
            </svg>
          </span>
          <span class="set-brand-name">{{ t('settings.title') }}</span>
        </div>

        <nav class="set-nav">
          <button v-for="[key, labelKey, icon] in sections" :key="key" type="button"
            class="wt-settings-navitem" :class="{ 'is-active': section === key }" @click="section = key">
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path :d="icon" /></svg>
            {{ t(labelKey) }}
          </button>
        </nav>

        <div class="set-side-foot">
          <button type="button" class="wt-settings-signout" @click="logout">
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M16 17l5-5-5-5M21 12H9M12 19H5V5h7" /></svg>
            {{ t('account.signOut') }}
          </button>
        </div>
      </aside>

      <!-- Right pane -->
      <div class="set-main">
        <div class="set-head">
          <div class="set-head-title">{{ t(sectionLabel) }}</div>
          <button type="button" class="wt-modal-x" :title="t('common.close')" @click="$emit('close')">×</button>
        </div>

        <div class="set-body">
          <template v-if="section === 'general'">
            <div class="set-section-h">
              <div class="set-section-title">{{ t('settings.general') }}</div>
              <div class="set-section-sub">{{ t('settings.generalSub') }}</div>
            </div>

            <div class="wt-grid">
              <div class="set-field">
                <label class="set-label">{{ t('settings.serverName') }}</label>
                <input v-model="form.server_name" class="wt-input" />
                <div class="set-help">{{ t('settings.serverNameHelp') }}</div>
              </div>
              <div class="set-field">
                <label class="set-label">{{ t('settings.gardenName') }}</label>
                <input v-model="form.garden_name" class="wt-input" />
                <div class="set-help">{{ t('settings.gardenNameHelp') }}</div>
              </div>
              <div class="set-field">
                <label class="set-label">{{ t('settings.timezone') }}</label>
                <select v-model="form.timezone" class="wt-input set-select">
                  <option v-for="tz in timezones" :key="tz" :value="tz">{{ tz }}</option>
                </select>
                <div class="set-help">{{ t('settings.timezoneHelp') }}</div>
              </div>
              <div class="set-field">
                <label class="set-label">{{ t('settings.weatherLocation') }}</label>
                <input v-model="form.weather_location" class="wt-input" :placeholder="t('settings.weatherLocationPlaceholder')" />
                <div class="set-help">{{ t('settings.weatherLocationHelp') }}</div>
              </div>
              <div class="set-field">
                <label class="set-label">{{ t('account.language') }}</label>
                <select v-model="form.language" class="wt-input set-select">
                  <option v-for="l in languages" :key="l.code" :value="l.code">{{ l.name }}</option>
                </select>
                <div class="set-help">{{ t('settings.languageHelp') }}</div>
              </div>
            </div>

            <button type="button" class="wt-btn primary set-save" :disabled="saving || loading" @click="save">
              {{ saving ? t('edit.saving') : t('settings.save') }}
            </button>
          </template>

          <div v-else class="set-placeholder">{{ t('settings.comingSoon') }}</div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped src="./SettingsModal.css"></style>
