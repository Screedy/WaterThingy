<script setup>
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { api } from '@/lib/api'
import { apiMessage } from '@/lib/errors'
import { useEscToClose } from '@/lib/useEscToClose'
import SelectInput from './SelectInput.vue'

const emit = defineEmits(['created', 'close'])
const { t } = useI18n()

useEscToClose(() => { if (!saving.value) emit('close') })

const TYPES = [
  ['balcony', 'M4 21V9l8-5 8 5v12M4 21h16M9 21v-6h6v6'],
  ['allotment', 'M9 4 3 6v14l6-2 6 2 6-2V4l-6 2-6-2zM9 4v14M15 6v14'],
  ['indoor', 'M3 11.5 12 4l9 7.5M5.5 10v9.5h13V10'],
  ['rooftop', 'M12 3v2M12 19v2M5.2 5.2l1.4 1.4M17.4 17.4l1.4 1.4M3 12h2M19 12h2M5.2 18.8l1.4-1.4M17.4 6.6l1.4-1.4M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8z'],
  ['greenhouse', 'M12 3 4 8v12h16V8l-8-5zM4 12h16M9 20v-8h6v8'],
  ['back_garden', 'M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 3 6 3 9a7 7 0 0 1-7 7h-4zM2 22c2-5 6-7 9-9'],
]
const timezones = (() => { try { return Intl.supportedValuesOf('timeZone') } catch { return ['UTC'] } })()
const browserTz = (() => { try { return Intl.DateTimeFormat().resolvedOptions().timeZone } catch { return 'UTC' } })()

const form = ref({ name: '', garden_type: '', description: '', timezone: browserTz })
const saving = ref(false)
const error = ref('')

async function create() {
  if (!form.value.name.trim()) return
  saving.value = true
  error.value = ''
  try {
    const g = await api.post('/gardens', {
      name: form.value.name.trim(),
      garden_type: form.value.garden_type || null,
      description: form.value.description.trim() || null,
      timezone: form.value.timezone || null,
    })
    emit('created', g)
  } catch (e) {
    error.value = apiMessage(e, { 403: 'pots.noPermission' }, 'garden.createError')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="wt-modal-overlay" @click.self="!saving && $emit('close')">
    <div class="ng-modal">
      <div class="imp-head">
        <span class="imp-head-ico">
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 3 6 3 9a7 7 0 0 1-7 7h-4z" /><path d="M2 22c2-5 6-7 9-9" /></svg>
        </span>
        <div>
          <div class="imp-title">{{ t('garden.newTitle') }}</div>
          <div class="imp-sub">{{ t('garden.newSub') }}</div>
        </div>
        <button type="button" class="wt-modal-x" :title="t('common.close')" @click="$emit('close')">×</button>
      </div>

      <div class="ng-body">
        <div class="cf-field"><label>{{ t('garden.name') }}</label><input v-model="form.name" class="wt-input" :placeholder="t('garden.namePlaceholder')" /></div>

        <div class="cf-field">
          <div class="ng-seclabel">{{ t('garden.type') }}</div>
          <div class="ng-types">
            <button v-for="[val, icon] in TYPES" :key="val" type="button" class="ng-type" :class="{ 'is-sel': form.garden_type === val }" @click="form.garden_type = form.garden_type === val ? '' : val">
              <span class="ng-type-ico"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path :d="icon" /></svg></span>
              <span class="ng-type-n">{{ t('garden.types.' + val) }}</span>
              <span class="ng-type-d">{{ t('garden.typeDesc.' + val) }}</span>
            </button>
          </div>
        </div>

        <div class="ng-grid">
          <div class="cf-field">
            <label>{{ t('garden.location') }} <span class="cf-opt">{{ t('plants.optional') }}</span></label>
            <div class="ng-loc">
              <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s-7-5.6-7-11a7 7 0 0 1 14 0c0 5.4-7 11-7 11z" /><circle cx="12" cy="10" r="2.4" /></svg>
              <input v-model="form.description" class="wt-input" :placeholder="t('garden.locationPlaceholder')" />
            </div>
          </div>
          <div class="cf-field">
            <label>{{ t('garden.timezone') }} <span class="cf-opt">{{ t('plants.optional') }}</span></label>
            <SelectInput v-model="form.timezone" class="wt-input"><option v-for="tz in timezones" :key="tz" :value="tz">{{ tz }}</option></SelectInput>
          </div>
        </div>

        <div v-if="error" class="imp-msg">{{ error }}</div>
      </div>

      <div class="imp-foot">
        <div class="ng-spacer"></div>
        <button type="button" class="wt-btn ghost" @click="$emit('close')">{{ t('common.cancel') }}</button>
        <button type="button" class="wt-btn primary" :disabled="!form.name.trim() || saving" @click="create">
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12l5 5 9-10" /></svg>
          {{ saving ? t('garden.creating') : t('garden.create') }}
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped src="./NewGardenModal.css"></style>
