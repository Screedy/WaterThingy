<script setup>
// First run: creates the first admin. LoginShell sends people here (and away) as needed.
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { api } from '@/lib/api'
import { apiMessage } from '@/lib/errors'
import { useAuthStore } from '@/stores/auth'
import LoginShell from '@/components/LoginShell.vue'

const router = useRouter()
const auth = useAuthStore()
const { t } = useI18n()

const form = ref({ display_name: '', email: '', password: '', server_name: '' })
const confirm = ref('')
const busy = ref(false)
const error = ref('')

const FIELDS = [
  ['display_name', 'invite.displayName', 'text', 'name'],
  ['email', 'login.email', 'email', 'email'],
  ['password', 'invite.password', 'password', 'new-password'],
]

async function submit() {
  error.value = ''
  if (!form.value.email) { error.value = t('login.errEmail'); return }
  if (form.value.password.length < 8) { error.value = t('invite.pwTooShort'); return }
  if (form.value.password !== confirm.value) { error.value = t('invite.pwMismatch'); return }
  busy.value = true
  try {
    await api.post('/setup', form.value)
  } catch (e) {
    error.value = apiMessage(e, { 409: 'setup.done', 422: 'setup.errEmail' }, 'login.errGeneric')
    busy.value = false
    return
  }
  // The account exists now, so if signing in fails the sign-in page is the way on.
  await auth.login(form.value.email, form.value.password).catch(() => {})
  router.replace(auth.isAuthenticated ? '/' : { name: 'login' })
}
</script>

<template>
  <LoginShell :title="t('setup.title')" :subtitle="t('setup.subtitle')">
    <form @submit.prevent="submit" novalidate>
      <div v-for="[key, label, type, autocomplete] in FIELDS" :key="key" class="login-field">
        <label class="login-label" :for="'wt-su-' + key">{{ t(label) }}</label>
        <div class="login-input-wrap">
          <input :id="'wt-su-' + key" v-model="form[key]" :type="type" class="login-input" :autocomplete="autocomplete" />
        </div>
      </div>
      <div class="login-field">
        <label class="login-label" for="wt-su-confirm">{{ t('invite.confirmPassword') }}</label>
        <div class="login-input-wrap">
          <input id="wt-su-confirm" v-model="confirm" type="password" class="login-input" autocomplete="new-password" />
        </div>
      </div>
      <div class="login-field">
        <label class="login-label" for="wt-su-server">{{ t('setup.serverName') }}</label>
        <div class="login-input-wrap">
          <input id="wt-su-server" v-model="form.server_name" type="text" class="login-input" placeholder="home-server-01" autocomplete="off" />
        </div>
      </div>

      <div v-if="error" class="login-error">{{ error }}</div>

      <button type="submit" class="login-btn" :disabled="busy">
        {{ busy ? t('invite.accepting') : t('setup.create') }}
      </button>
    </form>
  </LoginShell>
</template>

<style scoped src="../components/LoginShell.css"></style>
