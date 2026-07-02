<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { api } from '@/lib/api'
import { toast } from '@/lib/toast'
import LoginShell from '@/components/LoginShell.vue'

const route = useRoute()
const router = useRouter()
const { t } = useI18n()

const token = typeof route.query.token === 'string' ? route.query.token : ''
const password = ref('')
const confirm = ref('')
const busy = ref(false)

async function submit() {
  if (password.value.length < 8) return toast(t('invite.pwTooShort'))
  if (password.value !== confirm.value) return toast(t('invite.pwMismatch'))
  busy.value = true
  try {
    await api.post('/auth/reset-password', { token, password: password.value })
    toast(t('resetPassword.done'), { type: 'success' })
    router.replace({ name: 'login' })
  } catch (e) {
    // fastapi-users' reset endpoint returns two different 400 shapes: a plain string for a
    // bad/expired token, or {code, reason} for a rejected password (reason is already the
    // human-readable message from UserManager.validate_password).
    if (e.detail?.reason) toast(e.detail.reason)
    else toast(t('resetPassword.badToken'))
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <LoginShell :title="t('resetPassword.title')" :subtitle="t('resetPassword.subtitle')">
    <div v-if="!token" class="login-hint">{{ t('resetPassword.noToken') }}</div>
    <form v-else @submit.prevent="submit" novalidate>
      <div class="login-field">
        <label class="login-label" for="wt-rp-pw">{{ t('invite.password') }}</label>
        <div class="login-input-wrap">
          <input id="wt-rp-pw" v-model="password" type="password" class="login-input"
            autocomplete="new-password" />
        </div>
      </div>
      <div class="login-field">
        <label class="login-label" for="wt-rp-confirm">{{ t('invite.confirmPassword') }}</label>
        <div class="login-input-wrap">
          <input id="wt-rp-confirm" v-model="confirm" type="password" class="login-input"
            autocomplete="new-password" @keyup.enter="submit" />
        </div>
      </div>

      <button type="submit" class="login-btn" :disabled="busy">
        {{ busy ? t('invite.accepting') : t('resetPassword.save') }}
      </button>
    </form>
    <RouterLink v-if="!token" class="login-btn" style="text-decoration: none; margin-top: 20px"
      :to="{ name: 'forgot-password' }">
      {{ t('forgotPassword.title') }}
    </RouterLink>
  </LoginShell>
</template>

<style scoped src="../components/LoginShell.css"></style>
