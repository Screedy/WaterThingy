<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useAuthStore } from '@/stores/auth'
import LoginShell from '@/components/LoginShell.vue'

const I_eye = 'M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8zM12 9a3 3 0 100 6 3 3 0 000-6z'
const I_eyeOff = 'M17.9 17.9A10.9 10.9 0 0112 20C5 20 1 12 1 12a18.5 18.5 0 015.1-5.9M9.9 4.2A10.5 10.5 0 0112 4c7 0 11 8 11 8a18.5 18.5 0 01-2.2 3.2M1 1l22 22M9.9 9.9a3 3 0 004.2 4.2'
const I_arrow = 'M5 12h14M12 5l7 7-7 7'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const { t } = useI18n()

const email = ref('')
const password = ref('')
const showPw = ref(false)
const remember = ref(false)
const loading = ref(false)
const error = ref('')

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
  <LoginShell :title="t('login.signIn')" :subtitle="t('login.welcome')">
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
        <RouterLink class="login-forgot" to="/forgot-password">{{ t('login.forgot') }}</RouterLink>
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
  </LoginShell>
</template>

<style scoped src="../components/LoginShell.css"></style>
