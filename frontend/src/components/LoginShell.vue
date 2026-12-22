<script setup>
// Shared chrome for every pre-auth page (sign in, forgot password, reset password): the
// left branding/stats panel + top-right lang/theme controls + the card wrapper. Callers
// only supply the card's title/subtitle and slot in their own form.
import { ref, computed, watch, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { api } from '@/lib/api'
import { languages, setLocale } from '@/i18n'
import SelectInput from './SelectInput.vue'
import BrandMark from './BrandMark.vue'

defineProps({
  title: { type: String, required: true },
  subtitle: { type: String, default: '' },
})

const I_moon = 'M21 12.8A9 9 0 1111.2 3a7 7 0 009.8 9.8z'
const I_sun = 'M12 4V2M12 22v-2M5.6 5.6L4.2 4.2M19.8 19.8l-1.4-1.4M4 12H2M22 12h-2M5.6 18.4l-1.4 1.4M19.8 4.2l-1.4 1.4M12 8a4 4 0 100 8 4 4 0 000-8z'

const { t, locale } = useI18n()
const route = useRoute()
const router = useRouter()

// Public instance banner (server name, version, live stats). Fetched pre-auth.
const info = ref(null)
const connection = ref('connecting') // 'connecting' | 'online' | 'offline'
const connText = computed(() =>
  t({ online: 'login.statusOnline', offline: 'login.statusOffline', connecting: 'login.statusConnecting' }[connection.value]),
)

onMounted(async () => {
  try {
    info.value = await api.get('/instance')
    connection.value = info.value.status === 'online' ? 'online' : 'offline'
    // A server without accounts has nobody to sign in, and /setup is closed once it has one.
    if (Boolean(info.value.setup_needed) !== (route.name === 'setup')) {
      router.replace({ name: info.value.setup_needed ? 'setup' : 'login' })
    }
  } catch {
    connection.value = 'offline'
  }
})

const dark = ref(localStorage.getItem('wt-login-dark') === '1')
watch(dark, (v) => localStorage.setItem('wt-login-dark', v ? '1' : '0'))
</script>

<template>
  <div class="login-root" :class="{ 'is-dark': dark }">
    <!-- Left panel -->
    <div class="login-left">
      <svg class="login-rings" viewBox="0 0 520 520" fill="none">
        <circle v-for="(r, i) in [60, 110, 160, 210, 260]" :key="i"
          cx="260" cy="260" :r="r" stroke="#34d399" stroke-width="1" />
        <circle cx="260" cy="260" r="20" fill="#34d399" opacity=".4" />
      </svg>

      <div class="login-brand">
        <div class="login-brand-mark"><BrandMark :size="24" /></div>
        <div>
          <div class="login-brand-name">WaterThing</div>
          <div class="login-brand-sub">{{ info?.server_name || 'home-server-01' }} · {{ connText }}</div>
        </div>
      </div>

      <div class="login-left-body">
        <div class="login-tagline">
          {{ t('login.taglineLine1') }}<br /><em>{{ t('login.taglineLine2') }}</em>
        </div>
        <div class="login-desc">{{ t('login.desc') }}</div>
        <div class="login-stats">
          <div>
            <div class="login-stat-val">{{ info ? info.stats.water_today_liters.toFixed(1) : '—' }}<span>L</span></div>
            <div class="login-stat-lbl">{{ t('login.statToday') }}</div>
          </div>
          <div>
            <div class="login-stat-val">{{ info ? info.stats.active_zones : '—' }}<span>{{ t('login.unitZones') }}</span></div>
            <div class="login-stat-lbl">{{ t('login.statActive') }}</div>
          </div>
          <div>
            <div class="login-stat-val">{{ info && info.stats.avg_moisture_percent != null ? Math.round(info.stats.avg_moisture_percent) : '—' }}<span>%</span></div>
            <div class="login-stat-lbl">{{ t('login.statMoisture') }}</div>
          </div>
        </div>
      </div>

      <div class="login-left-foot">v{{ info?.version || '—' }}</div>
    </div>

    <!-- Right panel -->
    <div class="login-right">
      <div class="login-top-controls">
        <SelectInput class="login-lang" :model-value="locale" @update:model-value="setLocale">
          <option v-for="l in languages" :key="l.code" :value="l.code">{{ l.name }}</option>
        </SelectInput>
        <button class="login-theme-btn" type="button" @click="dark = !dark"
          :title="dark ? t('login.toLight') : t('login.toDark')">
          <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor"
            stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
            <path :d="dark ? I_sun : I_moon" />
          </svg>
        </button>
      </div>

      <div class="login-card">
        <div class="login-card-head">
          <div class="login-card-title">{{ title }}</div>
          <div v-if="subtitle" class="login-card-sub">{{ subtitle }}</div>
        </div>

        <slot />
      </div>
    </div>
  </div>
</template>

<style scoped src="./LoginShell.css"></style>
