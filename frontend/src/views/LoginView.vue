<script setup>
import { ref, computed, watch, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useAuthStore } from '@/stores/auth'
import { api } from '@/lib/api'
import { languages, setLocale } from '@/i18n'
import SelectInput from '@/components/SelectInput.vue'

// --- icon paths (from the WaterThing design) ---
const I_eye = 'M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8zM12 9a3 3 0 100 6 3 3 0 000-6z'
const I_eyeOff = 'M17.9 17.9A10.9 10.9 0 0112 20C5 20 1 12 1 12a18.5 18.5 0 015.1-5.9M9.9 4.2A10.5 10.5 0 0112 4c7 0 11 8 11 8a18.5 18.5 0 01-2.2 3.2M1 1l22 22M9.9 9.9a3 3 0 004.2 4.2'
const I_moon = 'M21 12.8A9 9 0 1111.2 3a7 7 0 009.8 9.8z'
const I_sun = 'M12 4V2M12 22v-2M5.6 5.6L4.2 4.2M19.8 19.8l-1.4-1.4M4 12H2M22 12h-2M5.6 18.4l-1.4 1.4M19.8 4.2l-1.4 1.4M12 8a4 4 0 100 8 4 4 0 000-8z'
const I_arrow = 'M5 12h14M12 5l7 7-7 7'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const { t, locale } = useI18n()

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
  } catch {
    connection.value = 'offline'
  }
})

const dark = ref(localStorage.getItem('wt-login-dark') === '1')
const email = ref('')
const password = ref('')
const showPw = ref(false)
const remember = ref(false)
const loading = ref(false)
const error = ref('')

watch(dark, (v) => localStorage.setItem('wt-login-dark', v ? '1' : '0'))

async function handleSubmit() {
  if (!email.value) { error.value = t('login.errEmail'); return }
  if (!password.value) { error.value = t('login.errPassword'); return }
  error.value = ''
  loading.value = true
  try {
    await auth.login(email.value, password.value, remember.value)
    const target = typeof route.query.redirect === 'string' ? route.query.redirect : '/'
    router.replace(target)
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}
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
        <div class="login-brand-mark">
          <svg viewBox="0 0 24 24" width="24" height="24" fill="none">
            <path d="M12 3.2C12 3.2 6.4 9 6.4 13.4a5.6 5.6 0 0011.2 0C17.6 9 12 3.2 12 3.2z" fill="rgba(255,255,255,.95)" />
            <path d="M12 18.2c0-3 .9-5.4 3.4-7" stroke="#047857" stroke-width="1.5" stroke-linecap="round" />
            <path d="M12 18.2c0-2.2-.6-3.9-2.3-5.2" stroke="#047857" stroke-width="1.5" stroke-linecap="round" opacity=".7" />
          </svg>
        </div>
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
          <div class="login-card-title">{{ t('login.signIn') }}</div>
          <div class="login-card-sub">{{ t('login.welcome') }}</div>
        </div>

        <form @submit.prevent="handleSubmit" novalidate>
          <div class="login-field">
            <label class="login-label" for="wt-email">{{ t('login.email') }}</label>
            <div class="login-input-wrap">
              <input id="wt-email" type="email" class="login-input" placeholder="you@example.com"
                v-model="email" @input="error = ''" autocomplete="email" spellcheck="false" />
            </div>
          </div>

          <div class="login-field">
            <label class="login-label" for="wt-pw">{{ t('login.password') }}</label>
            <div class="login-input-wrap">
              <input id="wt-pw" :type="showPw ? 'text' : 'password'" class="login-input has-btn"
                placeholder="••••••••••" v-model="password" @input="error = ''"
                autocomplete="current-password" />
              <button type="button" class="login-input-btn" tabindex="-1" @click="showPw = !showPw"
                :title="showPw ? t('login.hidePassword') : t('login.showPassword')">
                <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor"
                  stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
                  <path :d="showPw ? I_eyeOff : I_eye" />
                </svg>
              </button>
            </div>
          </div>

          <div v-if="error" class="login-error">{{ error }}</div>

          <div class="login-row">
            <label class="login-check-label" @click.prevent="remember = !remember">
              <div class="login-check" :class="{ 'is-checked': remember }">
                <svg v-if="remember" viewBox="0 0 12 12" width="11" height="11" fill="none"
                  stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M2 6l3 3 5-5" />
                </svg>
              </div>
              {{ t('login.rememberMe') }}
            </label>
            <a class="login-forgot" href="#" @click.prevent>{{ t('login.forgot') }}</a>
          </div>

          <button type="submit" class="login-btn" :disabled="loading">
            <span v-if="loading" class="login-btn-loading">
              <svg class="login-spinner" width="16" height="16" viewBox="0 0 24 24" fill="none"
                stroke="currentColor" stroke-width="2.5" stroke-linecap="round">
                <path d="M12 2v4M12 18v4M4.9 4.9l2.8 2.8M16.3 16.3l2.8 2.8M2 12h4M18 12h4M4.9 19.1l2.8-2.8M16.3 7.7l2.8-2.8" />
              </svg>
              {{ t('login.signingIn') }}
            </span>
            <template v-else>
              {{ t('login.signIn') }}
              <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor"
                stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path :d="I_arrow" />
              </svg>
            </template>
          </button>
        </form>
      </div>
    </div>
  </div>
</template>

<style scoped src="./LoginView.css"></style>
